import cupy as cp
import cupyx.scipy.ndimage as cnd
import numpy as np

m = np.zeros((96, 96, 96), np.uint8)
m[48] = 1  # one predicted sheet, the plane z = 48
m_gpu = cp.asarray(m)  # _compute_pred_dt_slab's mask is uint8 0/1 like this
bad = cnd.distance_transform_edt(~m_gpu)  # the slab builder's outside distance
good = cnd.distance_transform_edt(m_gpu == 0)
for z in (49, 56, 76, 95):
    print(z - 48, round(float(bad[z, 48, 48]), 2), float(good[z, 48, 48]))
print("background voxels in ~m:", int((~m_gpu == 0).sum()))
