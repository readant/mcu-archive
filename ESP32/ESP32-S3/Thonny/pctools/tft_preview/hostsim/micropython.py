"""⚠️ 仅宿主端使用：本文件故意与固件内建模块同名（micropython），用于在 PC 上替身。
绝不拷贝到板子上 —— 否则会遮蔽真正的 micropython 模块。
"""


def const(x):
    return x


def alloc_emergency_exception_buf(n):
    pass
