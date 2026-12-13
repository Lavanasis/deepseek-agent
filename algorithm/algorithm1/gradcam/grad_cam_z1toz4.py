import os
import torch
import torch.nn.functional as F
import matplotlib.pyplot as plt
import numpy as np
import cv2
from PIL import Image
from torchvision import transforms
from models.MI_Net_original import MI_Net  # 导入你之前创建的模型
import random
import torch.backends.cudnn as cudnn
from models.resnet import resnet34
import torch
import torch.nn.functional as F
import numpy as np
import cv2
import os
from PIL import Image
from torchvision import transforms, models
import matplotlib.pyplot as plt
import random
import torch.backends.cudnn as cudnn

# 固定随机种子
def set_random_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    cudnn.deterministic = True
    cudnn.benchmark = False


class GradCAM:
    def __init__(self, model, target_layers):
        """
        初始化 Grad-CAM 对象，模型和目标层
        :param model: 用于推断的模型
        :param target_layers: 我们要计算 Grad-CAM 的目标层（融合后的最终特征层）
        """
        self.model = model
        self.target_layers = target_layers
        self.feature_maps = []
        self.gradients = []
      
        # 注册钩子函数
        for layer in self.target_layers:
            layer.register_forward_hook(self.save_feature_maps)
            layer.register_full_backward_hook(self.save_gradients)

    def save_feature_maps(self, module, input, output):
        """保存目标层的特征图"""
        self.feature_maps.append(output)
        
    def save_gradients(self, module, grad_input, grad_output):
        """保存目标层的梯度"""
        self.gradients.append(grad_output[0])

    def get_heatmap(self, input_image, target_class):
        # 多层特征图加权计算
        self.model.zero_grad()
        output = self.model(input_image)

        # 获取指定区域的预测结果
        p_y_given_fi = output['p_y_given_f_all']

        # 获取指定类别的概率
        loss = p_y_given_fi[0, target_class]  # 因为 p_y_given_fi 是一个形状为 [1, 2] 的张量，取第一维的第一个值

        # 反向传播
        loss.backward(retain_graph=True)

        # 多层特征图融合
        feature_map_sum = 0
        gradient_sum = 0
        for i in range(len(self.feature_maps)):
            # 克隆特征图和梯度
            feature_map = self.feature_maps[i].clone()  # 克隆特征图
            gradient = self.gradients[i].clone()  # 克隆梯度

            feature_map = self.feature_maps[i]
            gradient = self.gradients[i]
            if len(gradient.shape) == 4:  # 确保是4D张量
                weights = torch.mean(gradient, dim=(2, 3), keepdim=True)  # 进行全局平均池化
            else:
                weights = torch.mean(gradient, dim=(1, 2), keepdim=True)

            feature_map_sum += feature_map * weights
            gradient_sum += weights

        # 加权后的特征图
        cam = torch.sum(feature_map_sum, dim=1, keepdim=True)

        # ReLU 激活，避免负值
        cam = F.relu(cam)

        cam = cam.squeeze().cpu().detach().numpy()
        cam = cv2.resize(cam, (input_image.shape[2], input_image.shape[3]), interpolation=cv2.INTER_LINEAR)

        # 归一化
        cam_min = np.min(cam)
        cam_max = np.max(cam)
        if cam_max - cam_min > 1e-6:
            cam = (cam - cam_min) / (cam_max - cam_min)
        else:
            cam = np.zeros_like(cam)  # 如果差值为0，归一化为0
  
        # # 将热力图转换为彩色（使用 jet colormap）
        cam_color = plt.cm.jet(cam)  # 使用 jet 彩色映射
        cam_color = cam_color[:, :, :3]  # 去掉 alpha 通道，保留 RGB

        return cam_color

    def overlay_heatmap(self, original_image, heatmap, alpha=0.5):
        """
        将热图叠加到原始图像上
        :param original_image: 原始图像
        :param heatmap: 热图
        :param alpha: 叠加比例
        :param mask: 人脸区域的掩膜 (可选)
        :return: 叠加后的图像
        """
        # 确保热图与原始图像具有相同的尺寸
        heatmap_resized = cv2.resize(heatmap, (original_image.shape[1], original_image.shape[0]))
        heatmap_resized = np.uint8(255 * heatmap_resized)

        # 叠加热图和原图像
        output_image = cv2.addWeighted(original_image, 1 - alpha, heatmap_resized, alpha, 0)
        return output_image

def load_image(image_path):
    """
    加载并预处理图像
    :param image_path: 图像路径
    :return: 预处理后的图像 Tensor
    """
    transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    image = Image.open(image_path).convert('RGB')  # 读取并转换为 RGB
    image = transform(image).unsqueeze(0)  # 增加 batch 维度
    return image

def check_image_class(image_path, model):
    """
    检查指定图像的预测类别（0：真脸，1：假脸）
    :param image_path: 图像路径
    :param model: 预训练模型
    """
    # 加载并预处理图像
    input_image = load_image(image_path)
    input_image = input_image.cuda()  # 如果使用 GPU

    # 运行模型前向传播
    output = model(input_image)
    p_y_given_fi = output['p_y_given_f_all']
    # 获取类别概率
    probabilities = torch.nn.functional.softmax(p_y_given_fi, dim=1)

    # 打印类别概率
    print(f"Class 0 Probability: {probabilities[0][0].item()}")
    print(f"Class 1 Probability: {probabilities[0][1].item()}")

    # 获取预测的类别
    predicted_class = torch.argmax(probabilities, dim=1)
    print(f"Predicted Class: {predicted_class.item()}")

    # 返回预测类别
    return predicted_class.item()

def process_images(image_path, output_folder, model, target_class=1):
    """
    处理特定图像并保存带有热图的图像
    :param image_path: 需要处理的图像路径
    :param output_folder: 输出图像文件夹路径
    :param model: 预训练模型
    :param target_class: 目标分类标签
    """
    # 创建输出文件夹
    os.makedirs(output_folder, exist_ok=True)

    # 加载和预处理图像
    input_image = load_image(image_path)
    input_image = input_image.cuda()  # 如果使用 GPU

    # 读取原始图像
    original_image = cv2.imread(image_path)  # 读取原始图像
    original_image = cv2.cvtColor(original_image, cv2.COLOR_BGR2RGB)  # 转换为 RGB

    # 遍历目标层，从1到4
    for i in range(1, 5):
        # 定义目标层
        target_layers = [getattr(model, f"region_{i}_layer")]

        # 创建 Grad-CAM 对象
        grad_cam = GradCAM(model, target_layers=target_layers)

        # 获取目标类别的热图
        cam = grad_cam.get_heatmap(input_image, target_class)

        # 将热图叠加到原始图像
        output_image = grad_cam.overlay_heatmap(original_image, cam)

        # 保存叠加后的图像
        image_name = f"z{i}.jpg"  # 输出文件名格式为 z1.jpg, z2.jpg, ...
        output_image_path = os.path.join(output_folder, image_name)
        cv2.imwrite(output_image_path, cv2.cvtColor(output_image, cv2.COLOR_RGB2BGR))
        print(f'Saved {image_name} to {output_image_path}')

if __name__ == "__main__":
    # 设置随机种子，确保每次运行时结果相同
    set_random_seed(42)

    # 加载预训练模型
    model = MI_Net(num_regions=4, num_classes=2)

    # 加载预训练模型的 checkpoint
    checkpoint = torch.load('/home/leo/project/Exposing-the-Deception/output/train_model/baseline_FF++LQCD2.pth')

    # 提取模型的 state_dict
    model.load_state_dict(checkpoint['state_dict'], strict=False)
    model.eval()  # 设置为评估模式
    model.cuda()  # 如果使用 GPU，确保模型在 GPU 上
  
    # 图像路径
    image_path = '/home/leo/project/Exposing-the-Deception/datasets/Celeb-DF-v2/Celeb-synthesis/id24_id25_0006/id24_id25_0006_14.jpg'

    # 输出图像文件夹路径
    output_folder = '/home/leo/project/Exposing-the-Deception/output/grad_cam_ours'
    
    predicted_class = check_image_class(image_path, model)
    # 处理图像并保存结果
    process_images(image_path, output_folder, model, target_class=1)
