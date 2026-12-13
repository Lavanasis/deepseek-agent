"""临时测试网络：匹配 weights/model_best.pth 的实际结构。

论文 MFA-Net 的四骨干应为 ResNet34 / ResNeXt101(WSL) / ResNet50(SSL) / ConvNeXt-Tiny，
对应 models/MI_Net_cnn.py。但仓库现有 model_best.pth 实际由
ResNet34 / DenseNet161 / MobileNetV3-Large / EfficientNet-B0 训练得到。

为先用现有权重跑通端到端检测，这里按 checkpoint 的真实结构复刻融合外壳
（CGA → CSRA → ChannelCompress → 双分类器），其余逻辑与 MI_Net_cnn 保持一致。

TODO(权重替换): 拿到与论文四骨干一致的 checkpoint 后，把 service/model_loader.py
切回 models.MI_Net_cnn，并删除本文件与已有测试权重。
"""

import torch
import torch.nn as nn
from torch.nn import init
from torchvision import models

from models.resnet import resnet34 as models_resnet34
from models.CGA import CGAFusion
from models.CSRA import ResidualAttention

import torch.nn.functional as F
import logging


class MI_Net(nn.Module):

    def __init__(self, model='resnet', num_regions=4, num_classes=2, freeze_fc=False, dropout=0.5) -> object:
        super(MI_Net, self).__init__()

        self.num_regions = num_regions
        logging.info(f'Now has {num_regions} region models')
        self.region_models = []

        # checkpoint 实际使用的四个分支（与论文不同，仅用于临时测试）
        model_choices = ['resnet34', 'densenet161', 'mobilenet_v3_large', 'efficientnet_b0']
        for i in range(4):
            if model_choices[i] == 'resnet34':
                # 仓库自带的 ResNet34：forward 已去掉 fc，直接输出 512 维特征
                layer = models_resnet34(pretrained=False)
            elif model_choices[i] == 'densenet161':
                layer = models.densenet161(weights=None)
            elif model_choices[i] == 'mobilenet_v3_large':
                layer = models.mobilenet_v3_large(weights=None)
            elif model_choices[i] == 'efficientnet_b0':
                layer = models.efficientnet_b0(weights=None)
            else:
                logging.error("please choose the type of backbone in Local Information Block.")

            layer_name = 'region_model{}'.format(i + 1)
            self.add_module(layer_name, layer)
            self.region_models.append(layer_name)

        in_size = get_output_size(getattr(self, 'region_model1'))

        # 融合模块
        self.cgafusion = CGAFusion(dim=in_size)

        self.residual_attention = ResidualAttention(channel=in_size * num_regions, num_class=num_classes, la=0.2)

        self.local_linears = []
        for i in range(num_regions):

            local_linear = nn.Linear(in_size * (num_regions - 1), num_classes)
            layer_name = 'local_linear{}'.format(i + 1)
            self.add_module(layer_name, local_linear)
            self.local_linears.append(layer_name)

        self.bottleneck = ChannelCompress(in_ch=in_size * num_regions, out_ch=in_size)

        self.baseline_linear = nn.Linear(in_size * num_regions, num_classes)

        self.linear = nn.Sequential(
            nn.Dropout(p=dropout),
            nn.Linear(in_size, num_classes)
        )

        self.linear_2 = nn.Linear(in_size * 7 * 7, num_regions * in_size)

        # 三个分支走 1000 维 ImageNet 分类输出，这里用 1x1 卷积对齐到 512 维
        self.conv_layers = nn.ModuleList([
            nn.Conv2d(in_channels=get_output_size(getattr(self, f'region_model{i+1}')),
                      out_channels=in_size, kernel_size=1)
            for i in range(1, num_regions)
        ])

        if freeze_fc:
            freeze(self.linear)

    def forward(self, x):
        features = []
        for i, layer_name in enumerate(self.region_models):
            layer = getattr(self, layer_name)
            feature = layer(x)
            features.append(feature)

        feature = features[0]
        feature = feature.unsqueeze(2).unsqueeze(3)
        feature = F.interpolate(feature, size=(7, 7), mode='bilinear', align_corners=False)

        for i in range(1, len(features)):
            features[i] = features[i].unsqueeze(2).unsqueeze(3)

            features[i] = self.conv_layers[i - 1](features[i])

            feature = self.cgafusion(feature, features[i])

        feature = feature.view(feature.size(0), -1)
        feature = self.linear_2(feature)

        attention_scores = self.residual_attention(feature.unsqueeze(2).unsqueeze(3))

        feature = feature * attention_scores.unsqueeze(2).unsqueeze(3)
        feature = feature.view(feature.size(0), -1, feature.size(3))
        feature = feature.mean(dim=1)

        p_y_given_f1_f2_f3_f4 = self.baseline_linear(feature)

        global_feature_z = self.bottleneck(feature)

        p_y_given_z = self.linear(global_feature_z)

        p_y_given_f1_fn_list = []

        for i, layer_name in enumerate(self.local_linears):
            local_linear = getattr(self, layer_name)
            tmp = features.copy()
            tmp.pop(i)
            for i in range(len(tmp)):
                if len(tmp[i].shape) == 4:
                    tmp[i] = tmp[i].view(tmp[i].size(0), -1)
            f1_fn_except_i = torch.cat(tmp, dim=1)
            f1_fn_except_i = f1_fn_except_i.flatten(1)

            p_y_given_f1_fn_except_i = local_linear(f1_fn_except_i)
            p_y_given_f1_fn_list.append(p_y_given_f1_fn_except_i)

        return {'p_y_given_z': p_y_given_z, 'p_y_given_f_all': p_y_given_f1_f2_f3_f4,
                'p_y_given_f1_fn_list': p_y_given_f1_fn_list}

    def initNetParams(self, net):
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
    def __init__(self, in_ch=2048, out_ch=256, dropout=0.5):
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

        add_block = nn.Sequential(*add_block)
        self.model = add_block

    def forward(self, x):
        x = self.model(x)
        return x


def get_output_size(net):
    input = torch.randn(1, 3, 224, 224)
    output = net(input)
    return output.size(1)
