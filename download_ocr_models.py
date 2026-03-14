import easyocr
import numpy as np

print('Downloading EasyOCR models (English + Hindi)... this may take 2-5 minutes')
reader = easyocr.Reader(['en', 'hi'], gpu=False, verbose=True)
dummy = np.ones((64, 200), dtype='uint8') * 255
result = reader.readtext(dummy)
print('OCR models ready and warmed up')
