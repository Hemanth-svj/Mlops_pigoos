###############################################################################
#                      PIG RE-IDENTIFICATION BENCHMARK DATASET                #
###############################################################################

The Pig Re-Identification (Re-ID) dataset was designed to support the benchmarking of individual pig recognition algorithms across different temporal points, as introduced in the "A Large-Scale Longitudinal Dataset for Pig Tracking and Re-Identification" article. This dataset focuses on the challenge of identifying the same individual pig across various days and developmental stages.

To create this dataset, individuals were randomly selected from the longitudinal study. For each selected pig, 250 images were selected at random for each imaging day. To standardise the input for re-identification models, each pig was cropped from the original high-resolution frame. The resulting crop was then scaled and centered on a 1,024 x 1,024 black background to maintain the original aspect ratio of the animal while providing a consistent input size.

Due to storage limitations, the re-identification subset features 60 separate pigs providing a sample of the morphological changes and visual variance encountered in the full study.

===============================================================================
IMAGE SPECIFICATIONS
===============================================================================

* Resolution: 1,024 x 1,024 pixels.
* Format: .png (RGB).
* Processing: Each image contains a single pig crop, scaled to fit and centered against a black background.
* Data distribution: 250 images per individual pig per imaging day.

===============================================================================
DATASET STATISTICS
===============================================================================

* Total Individuals: 60 unique pigs.
* Images per Identity: 250 images per acquisition day.
* Total Images: Approx. 1,783 +/- 307 images (depending on the number of days per pig).
* Variation: Includes images of the same individuals across multiple weeks.

===============================================================================
DIRECTORY STRUCTURE
===============================================================================

The data is organised by unique pig identity that consists of the pig's group number and the Electronic Identification (EID) assigned to the pig. Each folder contains the temporal sequences for that specific individual:

PigReIdentification.zip:
|--- G1_19/
|    |--- [CameraInfo]_[Date]_[Time]_[FrameIndex].png
|    |--- [CameraInfo]_[Date]_[Time]_[FrameIndex].png
|    |--- ...
|--- G1_20/
|    |--- [CameraInfo]_[Date]_[Time]_[FrameIndex].png
|    |--- ...
|--- G1_22/
|    |--- ...
|

###############################################################################