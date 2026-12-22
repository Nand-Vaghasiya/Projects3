# Third-party notices

The root MIT license covers original project code. This repository distributes no third-party weights or external training corpora. Dependency and model authors retain their respective rights. Review upstream terms before use or redistribution.

| Use | External project and upstream terms |
| --- | --- |
| Local services | [FastAPI](https://github.com/fastapi/fastapi) (MIT), [Uvicorn](https://github.com/Kludex/uvicorn) (BSD), [HTTPX](https://github.com/encode/httpx) (BSD), [python-multipart](https://github.com/Kludex/python-multipart) (Apache-2.0) |
| Numerical work | [NumPy](https://numpy.org/), [SciPy](https://scipy.org/), [scikit-learn](https://scikit-learn.org/), [PyTorch](https://github.com/pytorch/pytorch) (BSD-family licenses) |
| Images and files | [Pillow](https://github.com/python-pillow/Pillow) (HPND), [Tesseract](https://github.com/tesseract-ocr/tesseract) (Apache-2.0), [Poppler](https://poppler.freedesktop.org/) (GPL, separate command), [XlsxWriter](https://github.com/jmcnamara/XlsxWriter) and [pypdf](https://github.com/py-pdf/pypdf) (BSD) |
| Video | [FFmpeg](https://ffmpeg.org/legal.html) (configuration dependent, separate commands), [OpenCV](https://opencv.org/license/) (Apache-2.0 for modern releases), [ONNX Runtime](https://github.com/microsoft/onnxruntime) (MIT) |
| Optional NLP | [Transformers](https://github.com/huggingface/transformers), [MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), [FLAN-T5-small](https://huggingface.co/google/flan-t5-small) (Apache-2.0 according to upstream cards) |
| Browser checks | [Playwright](https://github.com/microsoft/playwright) (Apache-2.0) |

The optional PPE adapter targets the 14-label order documented by [Hexmon](https://huggingface.co/Hexmon/vyra-yolo-ppe-detection) for its YOLOv8m model trained on [PPE Combined Model v4](https://universe.roboflow.com/roboflow/personal-protective-equipment-combined-model). Hexmon lists CC BY 4.0. [Ultralytics licensing](https://www.ultralytics.com/license) may also affect derived models. We do not bundle Ultralytics software or these weights, claim ownership of them or grant permission to redistribute them. Check the entire model lineage before deployment. The default demo uses original synthetic material.

The optional cross-dataset benchmark reads [Construction-PPE, Ultralytics](https://docs.ultralytics.com/datasets/detect/construction-ppe/) (CC BY 4.0 per upstream). It maps five labels for evaluation only. Only aggregate counts are reported. No source images or modified copies are published.

Optional person model from [OpenCV Zoo, YOLOX](https://huggingface.co/opencv/object_detection_yolox), credited to Sri Siddarth Chakaravarthy and OpenCV, Apache-2.0 per its model card. The original detector architecture is from [Megvii](https://github.com/Megvii-BaseDetection/YOLOX). This repository implements a standalone inference adapter and does not distribute the model.
