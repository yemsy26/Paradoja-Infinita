"""Renderizado en GPU (OpenGL headless via moderngl) -> bytes RGB24 por frame."""
import time
from pathlib import Path

import moderngl
import numpy as np

from .config import VideoSpec
from .scene import Scene, shader_static
from .timeline import Timeline

_VERT = """
#version 330
in vec2 in_pos;
void main() { gl_Position = vec4(in_pos, 0.0, 1.0); }
"""


class GpuRenderer:
    def __init__(self, spec: VideoSpec, scene: Scene):
        self.spec = spec
        self.ctx = moderngl.create_standalone_context(require=330)
        self.gpu_name = self.ctx.info["GL_RENDERER"]

        src = (Path(__file__).parent / "shaders" / "scene.frag").read_text(encoding="utf-8")
        self.prog = self.ctx.program(vertex_shader=_VERT, fragment_shader=src)
        quad = self.ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4").tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(quad, "2f", "in_pos")])
        self.fbo = self.ctx.simple_framebuffer((spec.width, spec.height), components=4)
        self.fbo.use()
        self._uniforms = {n: self.prog[n] for n in self.prog if isinstance(self.prog[n], moderngl.Uniform)}
        self.mode = scene.mode
        self._set({"u_res": (float(spec.width), float(spec.height)), **shader_static(scene)})

    def _set(self, values: dict):
        for name, val in values.items():
            u = self._uniforms.get(name)
            if u is None:
                continue
            if isinstance(val, (bytes, bytearray)):
                u.write(val)
            else:
                u.value = val

    def frames(self, timeline: Timeline):
        """Generador de frames RGB24 (bytes) a spec.fps."""
        spec = self.spec
        t0 = time.perf_counter()
        for i in range(spec.frames):
            ufs = timeline.uniforms(i / spec.fps)
            ufs.pop("_act", None)
            ufs.pop("_type", None)
            self._set(ufs)
            self.vao.render(moderngl.TRIANGLE_STRIP)
            yield self.fbo.read(components=3, alignment=1)
            if (i + 1) % 600 == 0:
                fps = (i + 1) / (time.perf_counter() - t0)
                print(f"  frame {i + 1}/{spec.frames}  ({fps:.0f} fps de render)", flush=True)
