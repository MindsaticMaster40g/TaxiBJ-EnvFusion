"""TaxiBJ dosyalarının alanlarını ve boyutlarını salt okunur denetler."""

import h5py

from traffic_model.config import FRAME_SHAPE, RAW_DIR


def inspect_file(path, fields):
    with h5py.File(path, "r") as source:
        print(path.name)
        for name, dataset in source.items():
            print(f"  {name}: {dataset.shape} {dataset.dtype}")

        # Her alanın ilk boyutu zaman damgası sayısıyla eşleşmeli.
        count = len(source["date"])
        if count == 0:
            raise ValueError(f"{path.name}: tarih dizisi boş")
        for name, shape in fields.items():
            expected = (count, *shape)
            if source[name].shape != expected:
                raise ValueError(f"{path.name}: {name} için beklenen {expected}")


if __name__ == "__main__":
    for year in (13, 14, 15, 16):
        path = RAW_DIR / f"BJ{year}_M32x32_T30_InOut.h5"
        inspect_file(path, {"date": (), "data": FRAME_SHAPE})

    weather = {"date": (), "Temperature": (), "WindSpeed": (), "Weather": (17,)}
    inspect_file(RAW_DIR / "BJ_Meteorology.h5", weather)
