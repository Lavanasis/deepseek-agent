import torch
from torch import nn
from torch.nn import init

class ResidualAttention(nn.Module):
    
    def __init__(self, channel=512, num_class=1000, la=0.2):
        super().__init__()
        self.la = la
        self.fc = nn.Conv2d(in_channels=channel, out_channels=num_class, kernel_size=1, stride=1, bias=False)
        self.fc_output = None

    def forward(self, x):
        b, c, h, w = x.shape
        y_raw = self.fc(x).flatten(2)  # b, num_class, h * w
        self.fc_output = y_raw
        y_avg = torch.mean(y_raw, dim=2)  # b, num_class
        y_max = torch.max(y_raw, dim=2)[0]  # b, num_class
        score = y_avg + self.la * y_max
        return score

if __name__ == '__main__':
    input = torch.randn(50, 512, 7, 7)  # 输入形状：50个样本，每个样本512个通道，7x7的空间维度
    resatt = ResidualAttention(channel=512, num_class=1000, la=0.2)
    output = resatt(input)  # 计算输出
    print(output.shape)  # 输出形状：torch.Size([50, 1000])
