"""パンゴン湖畔のメラク村から北を見た稜線を計算し、scripts/ridge.json に保存する。

通常は実行不要 (結果の ridge.json をコミットしてある)。numpy と Pillow が必要。
使い方: python3 scripts/build_ridge.py <標高データを置くフォルダ>

標高データ: Copernicus DEM GLO-30 (必要な区画だけ、約 8MB を自動で取得する)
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

LAT, LON = 33.803, 78.597  # メラク村
WIDTH, STEP = 1600, 4  # 出力する横幅と間隔 (SVG の座標)
NORTH_X = 860  # 真北を置く x。build_site.py の星の中心と合わせる
SPAN = 70  # 横幅に入れる角度 (度)
RELIEF = 0.7  # 高さの倍率。1 で実際の縦横比
SPLIT = 9000  # この距離 (m) より近い山を手前の層にする
FAR = 36000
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
    name = f"Copernicus_DSM_COG_10_N{lat}_00_E078_00_DEM"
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
    # 北緯 35-33 度、東経 78-79 度の 1 秒格子
    cols = (int((LON - 78) * 3600) - 300, 3600)
    grid = np.vstack([
        load(folder, 34, (3073, 3600), cols),
        load(folder, 33, (0, int((34 - LAT) * 3600) + 60), cols),
    ])

    def height(lat, lon):
        row, col = (35 - lat) * 3600, (lon - 78) * 3600
        i, j = row.astype(int), col.astype(int)
        v, u = row - i, col - j
        top = grid[i, j] * (1 - u) + grid[i, j + 1] * u
        bottom = grid[i + 1, j] * (1 - u) + grid[i + 1, j + 1] * u
        return top * (1 - v) + bottom * v

    scale = WIDTH / SPAN
    azimuth = np.radians((np.arange(0, WIDTH + 1, STEP) - NORTH_X) / scale)[:, None]
    distance = np.arange(150, FAR, 15.0)
    lat = LAT + np.degrees(distance * np.cos(azimuth) / EARTH)
    lon = LON + np.degrees(
        distance * np.sin(azimuth) / (EARTH * math.cos(math.radians(LAT)))
    )
    eye = height(np.array([LAT]), np.array([LON]))[0] + 2
    # 地球の丸みと大気差を引いた見かけの仰角
    drop = distance**2 / (2 * EARTH) * 0.87
    angle = np.degrees(np.arctan2(height(lat, lon) - eye - drop, distance))
    if np.isnan(angle).any():
        raise ValueError("標高データの範囲が足りません")
    # 湖面からの高さ (SVG の座標)
    layers = {
        name: np.round(np.maximum(part.max(axis=1), 0) * scale * RELIEF).astype(int).tolist()
        for name, part in (("far", angle), ("near", angle[:, distance < SPLIT]))
    }
    output = Path(__file__).with_name("ridge.json")
    output.write_text(json.dumps({"step": STEP, **layers}) + "\n", encoding="utf-8")
    print(f"視点 {eye:.0f}m", {name: max(ys) for name, ys in layers.items()})


if __name__ == "__main__":
    main()
