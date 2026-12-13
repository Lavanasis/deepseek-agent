import torch
import torch.nn as nn
from models.resnet import resnet34,resnet18,resnet50
from models.resnext import resnext101_32x8d_wsl
from models.efficientnet import EfficientNet
from torch.nn import init
from models.CGA import CGAFusion 
from models.CSRA import ResidualAttention
from torchvision import models
from torchvision.models import (
    ResNet18_Weights, ResNet34_Weights,
    ResNet50_Weights, DenseNet121_Weights,ConvNeXt_Tiny_Weights
)

import torch.nn.functional as F
import logging
from pathlib import Path


class MI_Net(nn.Module):
    
    def __init__(self, model='resnet',num_regions=4,num_classes=2,freeze_fc=False,dropout=0.5)-> object:
        super(MI_Net, self).__init__()

        self.num_regions=num_regions
        logging.info(f'Now has {num_regions} region models')
        self.region_models = []
        # self.region_models = nn.ModuleList()  # 使用 nn.ModuleList 存储模型

        model_choices = ['resnet34', 'resnext', 'resnet50', 'ConvNeXt']
        for i in range(4):
            # 获取不同的网络模型
            if model_choices[i] == 'resnext':
                layer = torch.hub.load('facebookresearch/WSL-Images', 'resnext101_32x8d_wsl')
            elif model_choices[i] == 'resnet34':
                layer =resnet34(pretrained=True)
            elif model_choices[i] == 'resnet50':
                layer = models.resnet50(pretrained=False)
                # ImageNet 初始化权重可选：缺失时由训练好的 checkpoint 覆盖
                weight_file = Path(__file__).resolve().parent / 'resnet50.pth'
                if weight_file.is_file():
                    state_dict = torch.load(weight_file)
                    layer.load_state_dict(state_dict, strict=False)
            elif model_choices[i] == 'ConvNeXt':
                layer = models.convnext_tiny(weights=ConvNeXt_Tiny_Weights.IMAGENET1K_V1)
                # for module in layer.modules(): 
                #     if isinstance(module, torch.nn.ReLU):
                #         module.inplace = False
           
            else:
                logging.error("please choose the type of backbone in Local Information Block.")
            
            #resnet : [1,512]

            # # 将模型对象（layer）添加到 region_models 中
            layer_name = 'region_model{}'.format(i + 1)
            self.add_module(layer_name, layer)
            self.region_models.append(layer_name)

            #FOR visualization:
            # 提取每个 region_model 的最后一层（用于可视化）
            region_model = getattr(self, layer_name)  # 获取当前 region_model

            if model_choices[i] == 'resnet34':
                # ResNet 的最后一层是 layer4[-1]
                setattr(self, f'region_{i+1}_layer', region_model.layer4[-1])
            elif model_choices[i] == 'ConvNeXt':
                setattr(self, f'region_{i+1}_layer', region_model.features[-1])
            elif model_choices[i] == 'resnext':
                setattr(self, f'region_{i+1}_layer', region_model.layer4[-1])
            elif model_choices[i] == 'resnet50':
                setattr(self, f'region_{i+1}_layer', region_model.layer4[-1])

            # if model_choices[i] in ('resnet34', 'densenet', 'mobilenet', 'vit'):
            #     region_model = getattr(self, layer_name)  # 获取当前 region_model
            #     setattr(self, f'region_{i+1}_layer', region_model.layer4[-1])  # 存储最后一层
        
        in_size = get_output_size(getattr(self, 'region_model1'))
        

        # 融合模块
        self.cgafusion = CGAFusion(dim=in_size)

        self.residual_attention = ResidualAttention(channel=in_size * num_regions, num_class=num_classes, la=0.2)
  

        self.local_linears = []
        for i in range(num_regions):

            local_linear=nn.Linear(in_size * (num_regions - 1), num_classes)
            layer_name = 'local_linear{}'.format(i + 1)
            self.add_module(layer_name, local_linear)
            self.local_linears.append(layer_name)

        self.bottleneck = ChannelCompress(in_ch=in_size*num_regions, out_ch=in_size)
        # self.global_model=ResNet_18()

        self.baseline_linear = nn.Linear(in_size*num_regions, num_classes)  # *(num_regions+1)

        self.linear = nn.Sequential(
            nn.Dropout(p=dropout),
            nn.Linear(in_size, num_classes)
        )


        self.linear_2 = nn.Linear(in_size * 7 * 7, num_regions*in_size)
        # self.linear = nn.Linear(in_size, num_classes)

        # 定义卷积层来调整通道数
        self.conv_layers = nn.ModuleList([
            nn.Conv2d(in_channels=get_output_size(getattr(self, f'region_model{i+1}')), 
                      out_channels=in_size, kernel_size=1) 
            for i in range(1, num_regions)
        ])

        if freeze_fc:
            freeze(self.linear)

    def forward(self, x):
        features=[]
        for i, layer_name in enumerate(self.region_models):
            layer = getattr(self, layer_name)
            feature = layer(x)
            features.append(feature)

        # feature = torch.cat(features, dim=1)#[64,2048]
        
        # 融合特征：可以选择逐个融合，或融合所有区域的特征
        feature = features[0]
        feature= feature.unsqueeze(2).unsqueeze(3)#【64,512,1,1】
        feature = F.interpolate(feature, size=(7, 7), mode='bilinear', align_corners=False)  # 扩展到 [64, 512, 7, 7]

        for i in range(1, len(features)):
            features[i] = features[i].unsqueeze(2).unsqueeze(3) 

            features[i] = self.conv_layers[i - 1](features[i]) 

            feature = self.cgafusion(feature, features[i])  # 使用 CGAFusion 融合特征 [64,512,7,7]
        
       
        feature = feature.view(feature.size(0), -1) #[64,25088]
        feature = self.linear_2(feature) #[64,2048]
        
        # 使用 ResidualAttention 加权融合后的特征
        attention_scores = self.residual_attention(feature.unsqueeze(2).unsqueeze(3))  # 需要保证输入是4D的

        # 应用 ResidualAttention 得到加权后的特征
        feature = feature * attention_scores.unsqueeze(2).unsqueeze(3)  # 根据注意力分数加权特征 #[64,2,64,2048]
        feature = feature.view(feature.size(0), -1, feature.size(3))  # shape: [64, 128, 2048]
        feature = feature.mean(dim=1)
        
        p_y_given_f1_f2_f3_f4=self.baseline_linear(feature) #全局特征的分类结果

        global_feature_z = self.bottleneck(feature) # Fusion layer

        p_y_given_z = self.linear(global_feature_z) #全局特征的分类结果（压缩后）

        p_y_given_f1_fn_list=[]

        for i, layer_name in enumerate(self.local_linears):
            local_linear = getattr(self, layer_name)
            tmp=features.copy()
            tmp.pop(i)
            for i in range(len(tmp)):
                if len(tmp[i].shape) == 4:  # 如果是4D张量
                    tmp[i] = tmp[i].view(tmp[i].size(0), -1)  
            f1_fn_except_i = torch.cat(tmp, dim=1)#[64,1536]
            f1_fn_except_i = f1_fn_except_i.flatten(1) 
           
            p_y_given_f1_fn_except_i=local_linear(f1_fn_except_i)
            p_y_given_f1_fn_list.append(p_y_given_f1_fn_except_i)#模型对于每个区域在去除该区域特征后的预测结果，局部线性分类器

        return {'p_y_given_z': p_y_given_z, 'p_y_given_f_all': p_y_given_f1_f2_f3_f4,
                'p_y_given_f1_fn_list': p_y_given_f1_fn_list}
    
    def initNetParams(self,net):
        '''Init net parameters.'''
        for m in net.modules():
            if isinstance(m, nn.Conv2d):
                init.xavier_uniform(m.weight)
                if m.bias:
                    init.constant(m.bias, 0)
            elif isinstance(m, nn.BatchNorm2d):
                init.constant(m.weight, 1)
                init.constant(m.bias, 0)
            elif isinstance(m, nn.Linear):
                init.normal(m.weight, std=1e-3)
                if m.bias:
                    init.constant(m.bias, 0)



def freeze(layer):
    for child in layer.children():
        for param in child.parameters():
            param.requires_grad = False

class ChannelCompress(nn.Module):
    def __init__(self, in_ch=2048, out_ch=256,dropout=0.5):
        """
        reduce the amount of channels to prevent final embeddings overwhelming shallow feature maps
        out_ch could be 512, 256, 128
        """
        super(ChannelCompress, self).__init__()
        num_bottleneck = 1000
        add_block = []
        add_block += [nn.Linear(in_ch, num_bottleneck)]
        add_block += [nn.BatchNorm1d(num_bottleneck)]
        add_block += [nn.ReLU()]
        add_block += [nn.Dropout(p=dropout)]
        add_block += [nn.Linear(num_bottleneck, 500)]
        add_block += [nn.BatchNorm1d(500)]
        add_block += [nn.ReLU()]
        add_block += [nn.Dropout(p=dropout)]
        add_block += [nn.Linear(500, out_ch)]

        # Extra BN layer, need to be removed
        #add_block += [nn.BatchNorm1d(out_ch)]

        add_block = nn.Sequential(*add_block)
        # add_block.apply(weights_init_kaiming)
        self.model = add_block

    def forward(self, x):
        x = self.model(x)
        return x

def get_output_size(net):
    # input = torch.randn(1,3,224, 224)
    input = torch.randn(1,3,224, 224)
    # torch.Size([250, 3, 224, 224])
    output=net(input)
    return output.size(1)