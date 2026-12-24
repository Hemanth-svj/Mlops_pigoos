###########################
PigDetect Benchmark Dataset
###########################

The PigDetect dataset was designed to support the benchmarking of pig detection algorithms from images as introduced in the "A Large-Scale Longitudinal Dataset for Pig Tracking and Re-Identification" article. To ensure both diversity and representation, the dataset is provided in two distinct subsets (allocation strategies), each containing 4,320 labelled images.

- **PigDetect-Random**: Frames sampled using standard random sampling across the acquired dataset.
- **PigDetect-IoU**: Frames sampled by targeting high-density scenarios (ranked by mean IoU).
- **PigDetect-YOLOv8** and **PigDetect-RTDETR**: YOLO and RT-DETR object detector models trained on the dataset selected at random. 
- **PigDetect-IoU-YOLO** and **PigDetect-IoU-RTDETR**: RT-DETR object detector models trained on the dataset selected using the high IoU strategy. 

================
Data Structure
================

The data is packaged in two archives (PigDetect-Random.zip and PigDetect-High_IoU.zip). Both follow the same structure:

PigDetect-[Strategy].zip/
|--- train/
|   |--- images/       # RGB frames (.jpg)
|   |--- labels/       # YOLO bounding box annotations format (.txt) and COCO metadata (.json)
|   |--- train_masks/  # Binary masks for instance segmentation (.png)
|--- valid/
|   |--- images/
|   |--- labels/
|   |--- valid_masks/
|── test/
    |--- images/
    |--- labels/
    |--- test_masks/

------------------------
Annotation Specifications
------------------------

For each image, annotations are provided in three formats:
1. YOLO Format: Found in /labels/*.txt (class_id x_center y_center width height).
2. COCO Format: An annotations_coco.json file is located within each split's /labels/ directory. 
3. Mask Format: Pixel-level masks provided as .png files for instance segmentation tasks located within [split name]_masks directory.  

------------------------
Trained model weights
------------------------

The trained model weights are provided for pig detection using two different object detection algorithms for both datasets (training schedule information is provided within the training_information.yaml file):

- **YOLOv8**: model sizes: n, s, m, l, x 
- **RT-DETR**: model sizes: l, x

====================
Dataset Description
====================

To ensure both diversity and representation, two data allocation strategies were applied. The first followed the standard practice by randomly sampling frames across the dataset. The second method targeted high-density scenarios by ranking frames according to the mean Intersection over Union (IoU) of all objects within each frame, and removing subsequent neighbouring frames (N = 5) to avoid over-representation of similar viewpoints. 

From the selected pool of images, the top 200 frames were retained for subsequent random sampling. For both allocation strategies, the same imaging days were used to define the training/validation/test splits. Fourteen imaging days (representing different groups, ages, and pen sizes) were assigned to the test subset (N = 280 frames), while the remaining 202 days formed the training and validation pool of images (N = 4,040 frames). 

For each imaging day and group, 20 frames were randomly selected from the curated subset. The final training/validation data was partitioned using a 90:10 split, while the testing subset was generated using separate held-out days, representing approx. 7% of the combined training and validation sets.
