# Supplementary Pig Behavior Annotations
## Independent Group Evaluation Dataset

This package provides supplementary video clips and
consolidated annotations used in the independent-group
evaluation of pig behavior recognition models.

### Package contents

- `clips/`: 414 original video clips.
- `annotations/anotacoes_consolidadas.json`:
  consolidated behavior and skeleton annotations.
- `metadata/`: original training class-index mappings,
  when available.
- `manifest.csv`: video inventory and SHA-256 hashes.
- `SHA256SUMS.txt`: checksums for integrity verification.

### Annotation structure

The consolidated JSON contains a `clipes` collection.
Each clip references a video file and includes
frame-level animal annotations, track identifiers,
behavior labels, and nine-point skeleton annotations.

This package preserves the original annotation JSON.

### Dataset information

Number of annotated clips: 414
Annotated frames per clip: 15

Behavior labels used in the six-class evaluation:
- walking
- running
- eating
- drinking
- lying awake
- sleeping

The consolidated annotations may also include
`exploring`, which was excluded from the
six-class evaluation.

### Model evaluation

The independent-group evaluation compares:
- DeGCN
- KP-TCN
- SlowFast
- ViTAM-SlowFast

Models were selected using their original validation
results, not their performance on the independent group.

### Associated code

https://github.com/franciscohws/pig-skeleton-image-behavior-recognition

Evaluation notebook:
https://github.com/franciscohws/pig-skeleton-image-behavior-recognition/blob/main/notebooks/05_independent_group_evaluation.ipynb

Trained model checkpoints:
https://github.com/franciscohws/pig-skeleton-image-behavior-recognition/releases/tag/models-v1.0

### Reproducibility

Video filenames are preserved exactly as referenced
in the consolidated annotation file.

No videos or annotations were altered during package
preparation. SHA-256 checksums are provided to verify
the copied files.

Class mapping files included: labels_map_6classes.json, labels_map_4classes.json.
Class mapping files not available: none.
