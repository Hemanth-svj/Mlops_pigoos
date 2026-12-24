#############################
PigTracking Benchmark Dataset
#############################

The PigTracking dataset was designed to support the benchmarking of pig tracking algorithms from videos as introduced in the "A Large-Scale Longitudinal Dataset for Pig Tracking and Re-Identification" article. It is intended to evaluate the temporal consistency and performance of multi-object tracking (MOT) algorithms.

To benchmark the MOT algorithms, ten 5-minute-long videos were selected for each frame rate condition (1, 2, and 5 FPS) to form representative test groups (with the exception of the 5 FPS set, where four videos were omitted due to Zenodo storage limits). The specific framerate for each sequence is indicated within the directory name. For the purposes of the article review, these selected 5-minute videos are included to demonstrate the dataset's complexity and annotation quality.

===============================================================================
FILE DESCRIPTIONS
===============================================================================

Each sequence directory contains the following data files/directories:

* gt.txt: Standard MOT ground truth file containing data for the full acquisition day.
* gt_filtered.txt: MOT ground truth file containing tracking information specific only to the frames provided within the directory.
* annotations.json: COCO-style ground truth metadata.
* mot_labels.txt: A formatted file providing extended instance-level metadata, including oriented bounding box (OBB) geometry, mask area, centroid coordinates, and unique identity color mappings.
* Video Frames: RGB frames (4,096 x 3,000, .jpg). The number of frames varies based on the chosen framerate for the specific sequence.
* segmented/: A directory containing pixel-level masks (.png) and bounding box information (.npy) for each instance.
* Tracker Results: .txt files containing baseline results from various MOT algorithms (BoostTrack, BotSort, ByteTrack, DeepOcSort, HybridSort, OcSort, SAM2, StrongSort) for direct performance comparison.

===============================================================================
DATASET STATISTICS
===============================================================================

* Total Acquisition: 22 groups of pigs imaged over a two-year period (a total of 216 acquisition days).
* Group Density: 7.62 +/- 1.87 pigs per frame.
* Selected Acquisitions: 12 groups of pigs imaged on 20 different days.
* Pig Age: Animals entered the study at 6 weeks of age, but the selected subsets represnt pigs of different ages.
* Session Length: The mean length of each imaging day was 47.34 +/- 42.86 minutes, only the 5-minute samples were selected for this tracking dataset.

===============================================================================
DIRECTORY STRUCTURE
===============================================================================

The data is organised by framerate (1, 2, and 5 FPS). Each ZIP archive follows this structure:

[1/2/5] FPS.zip:
|--- G3_17JUL24_RGB/
|    |--- segmented/
|    |    |--- [Image_Name].npy
|    |    |--- [Image_Name].png
|    |--- annotations.json	  # COCO-style ground truth metadata.
|    |--- mot_labels.txt      # A formatted file providing extended instance-level metadata
|    |--- gt.txt			  # Ground-truth annotations for the entire day’s data acquisition.
|    |--- gt_filtered.txt	  # Ground-truth annotations only for the frames included in this directory.
|    |--- BoostTrack.txt      # Algorithm result
|    |--- BotSort.txt         # Algorithm result
|    |--- ByteTrack.txt       # Algorithm result
|    |--- DeepOcSort.txt      # Algorithm result
|    |--- HybridSort.txt      # Algorithm result
|    |--- OcSort.txt          # Algorithm result
|    |--- SAM2.txt            # Algorithm result
|    |--- StrongSort.txt      # Algorithm result
|    |--- [Frame_0001].jpg
|    |--- [Frame_0002].jpg
|    |--- ...
|    |--- ...
|--- G6_26JUN24_RGB/
|    |--- ...
|