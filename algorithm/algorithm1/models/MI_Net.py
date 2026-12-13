import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import models
from torchvision.models import (
    resnet34, ResNet34_Weights, resnet50,
    convnext_tiny, ConvNeXt_Tiny_Weights
)
import logging


class ChannelCompress(nn.Module):
    def __init__(self, in_ch=2048, out_ch=256, dropout=0.5):
        super(ChannelCompress, self).__init__()
        self.model = nn.Sequential(
            nn.Linear(in_ch, 1000),
            nn.BatchNorm1d(1000),
            nn.ReLU(),
            nn.Dropout(p=dropout),
            nn.Linear(1000, 500),
            nn.BatchNorm1d(500),
            nn.ReLU(),
            nn.Dropout(p=dropout),
            nn.Linear(500, out_ch)
        )

    def forward(self, x):
        return self.model(x)


def get_output_size(net):
    input = torch.randn(1, 3, 224, 224)
    output = net(input)
    return output.size(1)


def freeze(layer):
    for param in layer.parameters():
        param.requires_grad = False


class MI_Net(nn.Module):
    def __init__(self, model='resnet',num_regions=4, num_classes=2, freeze_fc=False, dropout=0.5):
        super(MI_Net, self).__init__()
        self.num_regions = num_regions
        self.region_models = []
        self.model_choices = ['resnet34', 'resnet34', 'resnet34', 'convnext']
        assert len(self.model_choices) == num_regions

        self.conv_layers = nn.ModuleList()

        for i in range(num_regions):
            model_type = self.model_choices[i]

            if model_type == 'resnet34':
                full_model = resnet34(weights=ResNet34_Weights.IMAGENET1K_V1)
                layer = nn.Sequential(*list(full_model.children())[:-2])  # output [B, 512, H, W]
                feature_dim = 512

            elif model_type == 'resnext':
                full_model = torch.hub.load('facebookresearch/WSL-Images', 'resnext101_32x8d_wsl')
                layer = nn.Sequential(*list(full_model.children())[:-2])  # output [B, 2048, H, W]
                feature_dim = 2048

            elif model_type == 'resnet50':
                full_model = resnet50(pretrained=False)
                state_dict = torch.load('models/resnet50.pth')
                full_model.load_state_dict(state_dict, strict=False)
                layer = nn.Sequential(*list(full_model.children())[:-2])
                feature_dim = 2048

            elif model_type == 'convnext':
                full_model = convnext_tiny(weights=ConvNeXt_Tiny_Weights.IMAGENET1K_V1)
                layer = full_model.features  # [B, 768, H, W]
                feature_dim = 768

            else:
                raise ValueError(f"Unsupported model type: {model_type}")

            layer_name = f'region_model{i+1}'
            self.add_module(layer_name, layer)
            self.region_models.append(layer_name)

            # 压缩通道为统一的 512 维
            self.conv_layers.append(nn.Conv2d(feature_dim, 512, kernel_size=1))

        self.local_linears = nn.ModuleList([
            nn.Linear(512 * (num_regions - 1), num_classes) for _ in range(num_regions)
        ])

        self.bottleneck = ChannelCompress(in_ch=512 * num_regions, out_ch=512)

        self.baseline_linear = nn.Linear(512 * num_regions, num_classes)

        self.linear = nn.Sequential(
            nn.Dropout(p=dropout),
            nn.Linear(512, num_classes)
        )

        if freeze_fc:
            freeze(self.linear)

    def forward(self, x):
        features = []
        for i, layer_name in enumerate(self.region_models):
            layer = getattr(self, layer_name)
            feat = layer(x)  # [B, C, H, W]
            feat = F.adaptive_avg_pool2d(feat, (1, 1))
            feat = self.conv_layers[i](feat)  # [B, 512, 1, 1]
            feat = feat.squeeze(-1).squeeze(-1)  # [B, 512]
            features.append(feat)

        feature_all = torch.cat(features, dim=1)  # [B, 2048]

        p_y_given_f_all = self.baseline_linear(feature_all)
        p_y_given_z = self.linear(self.bottleneck(feature_all))

        p_y_given_f1_fn_list = []
        for i in range(self.num_regions):
            other_feats = [features[j] for j in range(self.num_regions) if j != i]
            concat_feat = torch.cat(other_feats, dim=1)
            p_y_given_f1_fn_list.append(self.local_linears[i](concat_feat))

        return {
            'p_y_given_z': p_y_given_z,
            'p_y_given_f_all': p_y_given_f_all,
            'p_y_given_f1_fn_list': p_y_given_f1_fn_list
        }