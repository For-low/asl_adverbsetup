from enum import Enum


class TaskTypes(Enum):
    eGesture = 0
    eMotion = 1


class MotionModes(Enum):
    eNone = 0
    eClassicalMode = 1
    eAIMode = 2
    eDeveloperMode = 3


class MotionGaits(Enum):
    eStance = 0
    eTrot = 1
    eWalk = 0
    eClimb = 1
