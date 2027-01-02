"""Whether games can use the graphics card."""

import pytest

from capabilities import in_vm, run


def test_vulkan_finds_the_graphics_card() -> None:
    if in_vm():
        pytest.skip("a VM has no graphics card")
    # Without a working driver, Vulkan falls back to the processor.
    assert "_GPU" in run("vulkaninfo --summary | grep deviceType")
