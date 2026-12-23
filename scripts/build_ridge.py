"""カラパタールから見たエベレスト周辺の稜線を計算し、scripts/ridge.json に保存する。

通常は実行不要 (結果の ridge.json をコミットしてある)。numpy と Pillow が必要。
使い方: python3 scripts/build_ridge.py <標高データを置くフォルダ>

標高データ: Copernicus DEM GLO-30 (必要な区画だけを自動で取得する)
"""

import io
import json
import math
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

VIEW = (27.9957, 86.8285)  # カラパタール
CENTER, SPAN = 107, 110  # 画面中央の方位と、横幅に入れる角度 (度)
WIDTH, STEP = 1600, 4  # 出力する横幅と間隔 (SVG の座標)
BASE_ANGLE, BASE_Y = 5, 750  # 仰角 5 度を y=750 に置く。縦横は同じ縮尺
SPLIT = 5600  # この距離 (m) より遠い山を奥の層にする
FAR = 16000
EARTH = 6371000
BUCKET = "https://copernicus-dem-30m.s3.amazonaws.com"


def fetch(path, url, start, size):
    """ファイルの一部だけを取得する。取得済みなら再利用する。"""
    if not path.exists():
        part = path.with_suffix(".part")
        span = f"{start}-{start + size - 1}"
        subprocess.run(["curl", "-fsS", "--max-time", "50", "-r", span, "-o", part, url], check=True)
        part.rename(path)
    return path.read_bytes()


def load(folder, lat, rows, cols):
    """必要な区画だけを読んだ 3600x3600 の標高 (ほかは NaN)。"""
    name = f"Copernicus_DSM_COG_10_N{lat}_00_E086_00_DEM"
    url = f"{BUCKET}/{name}/{name}.tif"
    tags = Image.open(io.BytesIO(fetch(folder / f"{lat}_head.bin", url, 0, 65536))).tag_v2
    size, across = tags[322], math.ceil(tags[256] / tags[322])
    if (tags[256], tags[257], tags[259], tags[317]) != (3600, 3600, 8, 3):
        raise ValueError(f"想定と違う形式の標高データです: {name}")
    blocks = [
        (row, col)
        for row in range(rows[0] // size, (rows[1] - 1) // size + 1)
        for col in range(cols[0] // size, (cols[1] - 1) // size + 1)
    ]

    def read(block):
        index = block[0] * across + block[1]
        data = fetch(folder / f"{lat}_{index}.bin", url, tags[324][index], tags[325][index])
        # 差分を戻し、バイトごとに分かれた浮動小数点数を組み立てる (TIFF predictor 3)
        raw = np.frombuffer(zlib.decompress(data), np.uint8).reshape(size, size * 4)
        raw = np.cumsum(raw, axis=1, dtype=np.uint8).reshape(size, 4, size)
        return raw.transpose(0, 2, 1).copy().view(">f4")[..., 0]

    grid = np.full((across * size, across * size), np.nan)
    with ThreadPoolExecutor(8) as pool:
        for (row, col), data in zip(blocks, pool.map(read, blocks)):
            grid[row * size : (row + 1) * size, col * size : (col + 1) * size] = data
    return grid[:3600, :3600]


def main():
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    # 北緯 29-27 度、東経 86-87 度の 1 秒格子。視点から FAR までの範囲だけを読む
    margin = FAR / 30 + 5
    row = (29 - VIEW[0]) * 3600
    cols = (int((VIEW[1] - 86) * 3600 - margin * 0.7), 3600)
    grid = np.vstack([
        load(folder, 28, (int(row - margin), 3600), cols),
        load(folder, 27, (0, int(row + margin) - 3600), cols),
    ])

    def height(lat, lon):
        row, col = (29 - lat) * 3600, (lon - 86) * 3600
        i, j = row.astype(int), np.minimum(col.astype(int), 3598)
        v, u = row - i, col - j
        top = grid[i, j] * (1 - u) + grid[i, j + 1] * u
        bottom = grid[i + 1, j] * (1 - u) + grid[i + 1, j + 1] * u
        return top * (1 - v) + bottom * v

    scale = WIDTH / SPAN
    azimuth = np.radians(CENTER + (np.arange(0, WIDTH + 1, STEP) - WIDTH / 2) / scale)[:, None]
    eye = height(np.array([VIEW[0]]), np.array([VIEW[1]]))[0] + 2
    distance = np.arange(100, FAR, 10.0)
    lat = VIEW[0] + np.degrees(distance * np.cos(azimuth) / EARTH)
    lon = VIEW[1] + np.degrees(
        distance * np.sin(azimuth) / (EARTH * math.cos(math.radians(VIEW[0])))
    )
    # 地球の丸みと大気差を引いた見かけの仰角
    drop = distance**2 / (2 * EARTH) * 0.87
    angle = np.degrees(np.arctan2(height(lat, lon) - eye - drop, distance))
    if np.isnan(angle).any():
        raise ValueError("標高データの範囲が足りません")
    layers = {
        name: np.round(BASE_Y - (part.max(axis=1) - BASE_ANGLE) * scale).astype(int).tolist()
        for name, part in (
            ("far", angle[:, distance >= SPLIT]),
            ("near", angle[:, distance < SPLIT]),
        )
    }
    output = Path(__file__).with_name("ridge.json")
    output.write_text(json.dumps({"step": STEP, **layers}) + "\n", encoding="utf-8")
    print(f"視点 {eye:.0f}m / データ内の最高点 {np.nanmax(grid):.0f}m")
    for name, ys in layers.items():
        print(name, "y", min(ys), "-", max(ys), "最高点の x", ys.index(min(ys)) * STEP)


if __name__ == "__main__":
    main()
