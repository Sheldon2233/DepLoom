"""Reproducible geometry fixture. All lengths in mm, times in ms.
No motor or camera connection. Three consecutive buffered frames end at time 0.
"""
from pathlib import Path
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
S = (-80, -40, 0)
SPEED = 0.100                  # mm/ms
V = 4                          # max centre displacement in 40 ms
Y = np.arange(-112,113)         # discrete rail states (mm)
N = len(Y)
NAMES = ("L","R")
DURATION=100
OFFSET=90.0
RADIUS = 46.
DISTANCE = 35.+RADIUS
BUFFER = 1.                    # geometric margin (mm)
SENSORS = ("A","B","C")
STRIPS = ((-160,-24),(-24,24),(24,160))
TICKS = np.arange(DURATION+1)
# Frozen cup displacements from the forward kinematics of the original setup.
motion = np.loadtxt(ROOT/'inputs/bowl_motion.csv', delimiter=',', skiprows=1)
assert np.array_equal(motion[:,0], TICKS) and motion.shape[1] == 5
LIFT = [motion[:,1:3], motion[:,3:5]]
HOLD = np.zeros_like(LIFT[0])

# Orthographic rays at x offsets in mm from the rail. Each unmasked ray
# returns 1 for the upper face and 0 for clear background.
THIN=(45.25,)
AREA=tuple(v+.25 for v in range(-44,45,4))+THIN
PIXELS=tuple(range(-158,159,4))

def jobs(visible,columns=THIN):
    # Public only: time, unmasked ray coordinates, ROI.
    return tuple((k,r,tuple((x,s) for s in v if a<=s<b for x in columns))
        for k,v in enumerate(visible) for r,(a,b) in zip(SENSORS,STRIPS)
        if any(a<=s<b for s in v))

def render(work,centres):
    # Rasterisation by ray/plane intersection with the top disk.
    return tuple(tuple(int(x*x+(s-centres[k])**2<=RADIUS**2) for x,s in rays)
       for k,_,rays in work)
