"""Metric geometry of the two-carton fixture. Distances in mm, times in ms."""
import numpy as np

CENTER = np.array([390.,0.,394.])
RAIL = 482.
BOX = np.array([28.,33.,42.])
TOP = 402.
TABLE = 300.
SIDE = (-1,1)
TARGET = np.array([615.,0.,347.])
STEP = np.array([40.,26.,0.])
DURATION = 200
LOAD_R = 35.
EPS = 2.
SPEED = .10
H = (40,80)

def xyz_at(side,t):
    s=(1-np.cos(np.pi*np.clip(t,0,DURATION)/DURATION))*.5
    return CENTER+STEP*np.array([1.,side,1.])*s
