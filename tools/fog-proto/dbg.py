import json, sys, numpy as np
from PIL import Image
src, out = sys.argv[1], sys.argv[2]
m = json.load(open(src + '/meta.json'))
raw = np.fromfile(src + '/dens.bin', dtype=np.float32).reshape(len(m['frames']), m['vh'], m['vw'], 3)
idx = [int(x) for x in sys.argv[3].split(',')]
tiles = []
for n in idx:
    d = np.clip(raw[n, :, :, 0], 0, 1)
    im = Image.fromarray((d * 255).astype(np.uint8)).resize((m['VW'], m['VH']), Image.BILINEAR).convert('RGB')
    px = im.load()
    k = m['frames'][n]['knight']
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            x, y = int(k['x']) + dx, int(k['y']) + dy
            if 0 <= x < m['VW'] and 0 <= y < m['VH']: px[x, y] = (255, 80, 40)
    tiles.append(im)
W, H = m['VW'], m['VH']
cols = 3
rows = (len(tiles) + cols - 1) // cols
sheet = Image.new('RGB', (W * cols + 4 * (cols - 1), H * rows + 4 * (rows - 1)), (200, 30, 30))
for i, t in enumerate(tiles): sheet.paste(t, ((i % cols) * (W + 4), (i // cols) * (H + 4)))
sheet = sheet.resize((sheet.width * 2 // 3, sheet.height * 2 // 3), Image.BILINEAR)
sheet.save(out)
