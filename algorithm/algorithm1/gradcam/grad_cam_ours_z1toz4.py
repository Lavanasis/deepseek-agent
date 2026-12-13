import os
import cv2
import torch
import random
import numpy as np
import torch.nn.functional as F
import torchvision.transforms as transforms
from PIL import Image
from torch.backends import cudnn
import matplotlib.pyplot as plt
from models.MI_Net_cnn import MI_Net
import gc
from PIL import UnidentifiedImageError
import shutil

plt.switch_backend('Agg')

def set_random_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    cudnn.deterministic = True
    cudnn.benchmark = False


class UnifiedGradCAM:
    def __init__(self, model, target_layers):
        self.model = model
        self.target_layers = target_layers
        self.feature_maps = []
        self.gradients = []

        for layer in self.target_layers:
            layer.register_forward_hook(self.save_feature_maps)
            layer.register_full_backward_hook(self.save_gradients)

    def save_feature_maps(self, module, input, output):
        self.feature_maps.append(output)

    def save_gradients(self, module, grad_input, grad_output):
        self.gradients.append(grad_output[0])

    def get_heatmap(self, input_image, target_class):
        self.feature_maps.clear()
        self.gradients.clear()

        self.model.zero_grad()
        output = self.model(input_image)
        p_y_given_fi = output['p_y_given_f_all']
        loss = p_y_given_fi[0, target_class]
        loss.backward()

        feature_map_sum = None
        for fmap, grad in zip(self.feature_maps, self.gradients):
            # ✅ 统一 reshape 逻辑移到这里
            if fmap.dim() == 3:
                B, N, C = fmap.shape
                fmap = fmap.permute(0, 2, 1).reshape(B, C, int(N**0.5), int(N**0.5))
            elif fmap.dim() == 2:
                fmap = fmap.unsqueeze(-1).unsqueeze(-1)

            if grad.dim() == 3:
                B, N, C = grad.shape
                grad = grad.permute(0, 2, 1).reshape(B, C, int(N**0.5), int(N**0.5))
            elif grad.dim() == 2:
                grad = grad.unsqueeze(-1).unsqueeze(-1)

            weights = torch.mean(grad, dim=(2, 3), keepdim=True)
            weighted_map = fmap * weights
            if feature_map_sum is None:
                feature_map_sum = weighted_map
            else:
                feature_map_sum += weighted_map
       

        feature_map_sum = None
        for fmap, grad in zip(self.feature_maps, self.gradients):
            if fmap is None or grad is None:
                continue
            weights = torch.mean(grad, dim=(2, 3), keepdim=True)
            weighted_map = fmap * weights
            if feature_map_sum is None:
                feature_map_sum = weighted_map
            else:
                feature_map_sum += weighted_map

        if feature_map_sum is None:
            raise ValueError("No feature maps were captured for Grad-CAM.")

        cam = torch.sum(feature_map_sum, dim=1, keepdim=True)
        cam = F.relu(cam).squeeze().cpu().detach().numpy()
        cam = cv2.resize(cam, (input_image.shape[2], input_image.shape[3]), interpolation=cv2.INTER_LINEAR)

        cam_min, cam_max = np.min(cam), np.max(cam)
        if cam_max - cam_min > 1e-6:
            cam = (cam - cam_min) / (cam_max - cam_min)
        else:
            cam = np.zeros_like(cam)

        cam_color = plt.cm.jet(cam)[:, :, :3]
        return cam_color

    def overlay_heatmap(self, original_image, heatmap, alpha=0.5):
        heatmap_resized = cv2.resize(heatmap, (original_image.shape[1], original_image.shape[0]))
        heatmap_resized = np.uint8(255 * heatmap_resized)
        return cv2.addWeighted(original_image, 1 - alpha, heatmap_resized, alpha, 0)


def load_image(image_path):
    try:
        image = Image.open(image_path).convert('RGB')
    except (UnidentifiedImageError, OSError) as e:
        print(f"[ERROR] Failed to load image with PIL: {image_path}, Error: {e}")
        return None
    transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    image = Image.open(image_path).convert('RGB')
    return transform(image).unsqueeze(0)


def check_image_class(image_path, model):
    input_image = load_image(image_path).cuda()
    output = model(input_image)
    p_y_given_fi = output['p_y_given_f_all']
    probs = torch.nn.functional.softmax(p_y_given_fi, dim=1)
    print(f"Class 0: {probs[0][0].item():.4f}, Class 1: {probs[0][1].item():.4f}")
    return torch.argmax(probs, dim=1).item()


def process_images(image_path, output_folder, model, target_class=1):
    
    os.makedirs(output_folder, exist_ok=True)
    input_image = load_image(image_path).cuda()
    original_image = cv2.cvtColor(cv2.imread(image_path), cv2.COLOR_BGR2RGB)

    for i in range(1, 5):
        target_layer = getattr(model, f"region_{i}_layer")
        cam_extractor = UnifiedGradCAM(model, [target_layer])
        cam = cam_extractor.get_heatmap(input_image, target_class)
        overlay = cam_extractor.overlay_heatmap(original_image, cam)
        path = os.path.join(output_folder, f"ours_z{i}.jpg")
        cv2.imwrite(path, cv2.cvtColor(overlay, cv2.COLOR_RGB2BGR))
        print(f"Saved: {path}")
        torch.cuda.empty_cache()
        torch.cuda.synchronize()
        gc.collect()
    

def process_single_region(image_path, output_folder, model, target_class=1, region_index=1):
    os.makedirs(output_folder, exist_ok=True)
    input_image = load_image(image_path).cuda()
    original_image = cv2.cvtColor(cv2.imread(image_path), cv2.COLOR_BGR2RGB)

    target_layer = getattr(model, f"region_{region_index}_layer")
    cam_extractor = UnifiedGradCAM(model, [target_layer])
    cam = cam_extractor.get_heatmap(input_image, target_class)
    overlay = cam_extractor.overlay_heatmap(original_image, cam)
    
    path = os.path.join(output_folder, f"ours_z{region_index}.jpg")
    cv2.imwrite(path, cv2.cvtColor(overlay, cv2.COLOR_RGB2BGR))
    print(f"Saved: {path}")

if __name__ == "__main__":
    set_random_seed(42)
    model = MI_Net(num_regions=4, num_classes=2).cuda()
    checkpoint = torch.load('output/train_model/新建文件夹/model_best.pth')
    model.load_state_dict(checkpoint['state_dict'], strict=False)
    model.eval()

    image_path = '/home/leo/project/Exposing-the-Deception/datasets/Celeb-DF-v2/Celeb-synthesis/id24_id25_0006/id24_id25_0006_14.jpg'
    output_folder = 'output/grad_cam_ours'
    os.makedirs(output_folder, exist_ok=True)

    # 复制假图像
    fake_img_name = os.path.basename(image_path)
    shutil.copy(image_path, os.path.join(output_folder, f"input_fake_image_{fake_img_name}"))

 
    pred_class = check_image_class(image_path, model)

 # 👉 修改这里的数字以选择不同的 region 层
    # target_region = 1
    # process_single_region(image_path, output_folder, model, target_class=pred_class, region_index=target_region)
    process_images(image_path, output_folder, model, target_class=pred_class)
