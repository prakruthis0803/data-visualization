# src/hotspots.py
import numpy as np
from sklearn.neighbors import KernelDensity

def make_grid(bounds, cellsize=0.005):
    minx, miny, maxx, maxy = bounds
    xs = np.arange(minx, maxx, cellsize)
    ys = np.arange(miny, maxy, cellsize)
    xv, yv = np.meshgrid(xs, ys)
    coords = np.vstack([xv.ravel(), yv.ravel()]).T
    return xs, ys, coords

def compute_kde(df, bandwidth=0.01, bounds=None, cellsize=0.005):
    xy = df[['Longitude','Latitude']].values
    if bounds is None:
        minx, miny = xy.min(axis=0)
        maxx, maxy = xy.max(axis=0)
        paddingx = (maxx - minx) * 0.05
        paddingy = (maxy - miny) * 0.05
        bounds = (minx - paddingx, miny - paddingy, maxx + paddingx, maxy + paddingy)
    xs, ys, grid_coords = make_grid(bounds, cellsize=cellsize)
    kde = KernelDensity(bandwidth=bandwidth)
    kde.fit(xy)
    log_dens = kde.score_samples(grid_coords)
    dens = np.exp(log_dens)
    dens_grid = dens.reshape(len(ys), len(xs))
    return xs, ys, dens_grid, bounds
