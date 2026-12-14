"""Extract complete embedded JPEG images without decoding proprietary RAW data."""
import io
import struct
from PIL import Image


def _jpeg_end(data, start):
    if data[start:start + 2] != b'\xff\xd8':
        return None
    pos = start + 2
    while pos < len(data):
        if data[pos] != 255:
            return None
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos >= len(data): return None
        marker = data[pos]; pos += 1
        if marker == 0xD9: return pos
        if marker in (0x00, 0xD8): return None
        if marker == 0x01 or 0xD0 <= marker <= 0xD7: continue
        if pos + 2 > len(data): return None
        size = int.from_bytes(data[pos:pos + 2], 'big')
        if size < 2 or pos + size > len(data): return None
        pos += size
        if marker == 0xDA:
            # Entropy-coded bytes use FF00 escapes and restart markers.
            while pos < len(data):
                found = data.find(b'\xff', pos)
                if found < 0: return None
                next_pos = found + 1
                while next_pos < len(data) and data[next_pos] == 255:
                    next_pos += 1
                if next_pos >= len(data): return None
                code = data[next_pos]
                if code == 0 or 0xD0 <= code <= 0xD7:
                    pos = next_pos + 1
                    continue
                pos = found
                break
    return None


def _largest_jpeg_stream(data):
    best, best_area, pos = None, -1, 0
    while True:
        start = data.find(b'\xff\xd8\xff', pos)
        if start < 0: break
        end = _jpeg_end(data, start)
        pos = end or start + 2
        if end is None: continue
        candidate = data[start:end]
        try:
            with Image.open(io.BytesIO(candidate)) as image:
                image.load()
                area = image.width * image.height
            if area > best_area:
                best, best_area = candidate, area
        except (OSError, ValueError):
            continue
    return best


def _cr3_prvw_jpeg(data):
    pos = 0
    while True:
        idx = data.find(b'PRVW', pos)
        if idx < 4: return None
        pos = idx + 4
        size = struct.unpack('>I', data[idx - 4:idx])[0]
        end = idx - 4 + size
        if size < 8 or end > len(data): continue
        jpeg = _largest_jpeg_stream(data[idx + 4:end])
        if jpeg: return jpeg


def extract_raw_preview(path):
    with open(path, 'rb') as source:
        data = source.read()
    jpeg = _cr3_prvw_jpeg(data) if b'ftypcrx' in data[:32] else None
    jpeg = jpeg or _largest_jpeg_stream(data)
    if not jpeg:
        raise ValueError('완전한 임베디드 JPEG 프리뷰가 없습니다')
    image = Image.open(io.BytesIO(jpeg))
    image.load()
    return image
