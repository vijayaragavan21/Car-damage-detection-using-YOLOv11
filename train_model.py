"""
Script to train YOLO model for car damage detection
Run this script after preparing your dataset
"""

from detection_model import CarDamageDetector, create_dataset_structure
from pathlib import Path

def main():
    print("=" * 60)
    print("YOLO Car Damage Detection - Training Script")
    print("=" * 60)
    
    # Check if dataset exists
    dataset_yaml = Path("dataset/dataset.yaml")
    
    if not dataset_yaml.exists():
        print("\nDataset structure not found. Creating...")
        create_dataset_structure()
        print("\n⚠️  Please add your training data before running training!")
        print("   - Add images to: dataset/train/images and dataset/val/images")
        print("   - Add labels to: dataset/train/labels and dataset/val/labels")
        return
    
    # Initialize detector
    print("\nInitializing YOLO model...")
    detector = CarDamageDetector(model_path="yolo11n.pt")
    
    # Training parameters
    epochs = 100
    img_size = 640
    
    print(f"\nTraining Configuration:")
    print(f"  - Epochs: {epochs}")
    print(f"  - Image Size: {img_size}")
    print(f"  - Dataset: {dataset_yaml}")
    
    # Start training
    print("\n🚀 Starting training...")
    print("This may take a while depending on your dataset size and hardware.")
    
    try:
        results = detector.train(
            data=str(dataset_yaml),
            epochs=epochs,
            imgsz=img_size
        )
        
        print("\n✅ Training completed successfully!")
        print("Results saved in: runs/detect/")
        print("\nCopy trained weights to: models/yolo11_car_damage.pt")
        
    except Exception as e:
        print(f"\n❌ Training failed: {str(e)}")
        print("\nMake sure:")
        print("  1. Dataset structure is correct")
        print("  2. Images and labels are properly formatted")
        print("  3. dataset.yaml file is correctly configured")

if __name__ == '__main__':
    main()
