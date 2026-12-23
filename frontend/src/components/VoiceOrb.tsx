import { useEffect, useRef, useState } from 'react';

export type OrbMode = 'idle' | 'listening' | 'speaking' | 'processing';

interface VoiceOrbProps {
  size?: number;
  mode?: OrbMode;
  volume?: number; // 0..1
  followCursor?: boolean;
  onClick?: () => void;
  ariaLabel?: string;
  className?: string;
}

const VERT_SRC = `
attribute vec2 a_pos;
varying vec2 v_uv;
void main() {
  v_uv = a_pos * 0.5 + 0.5;
  gl_Position = vec4(a_pos, 0.0, 1.0);
}
`;

const FRAG_SRC = `
precision mediump float;
varying vec2 v_uv;
uniform float u_time;
uniform float u_hover;
uniform float u_pulse;
uniform float u_volume;
uniform vec2 u_tilt;
uniform float u_mode; // 0 idle, 1 listening, 2 speaking, 3 processing

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
    mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

void main() {
  vec2 p = (v_uv - 0.5) * 2.0;
  p += u_tilt * 0.08;
  float r = length(p);
  float angle = atan(p.y, p.x);

  float speed = 0.55 + u_hover * 0.25 + u_pulse * 1.4 + u_volume * 1.6 + (u_mode == 3.0 ? 1.1 : 0.0);
  float t = u_time * speed;

  float swirl = noise(vec2(cos(angle) * 1.8 + t * 0.6, sin(angle) * 1.8 - t * 0.45));
  float swirl2 = noise(vec2(p.x * 2.4 - t * 0.4, p.y * 2.4 + t * 0.5));
  float combined = swirl * 0.6 + swirl2 * 0.4;

  float baseRadius = 0.58 + u_volume * 0.09 + sin(t * 1.2 + angle * 2.0) * 0.018;
  float ringDist = abs(r - baseRadius - (combined - 0.5) * 0.14);

  float ringCore = smoothstep(0.11 + u_volume * 0.04, 0.012, ringDist);
  float outerHalo = smoothstep(0.36, 0.04, ringDist) * (0.42 + u_hover * 0.22 + u_volume * 0.35);
  float innerVoid = smoothstep(0.55, 0.15, r);

  // Click ripple ring
  float rippleRadius = (1.0 - u_pulse) * 1.15;
  float ripple = smoothstep(0.045, 0.0, abs(r - rippleRadius)) * u_pulse * 0.85;

  // Palette: Saffron Ember (#E8622C), Warm Gold (#F49342), Deep Plum (#160F1D)
  vec3 ember = vec3(0.910, 0.384, 0.173);
  vec3 gold = vec3(0.957, 0.576, 0.259);
  vec3 plum = vec3(0.086, 0.059, 0.114);
  vec3 emeraldTint = vec3(0.133, 0.773, 0.369);

  float arcMix = 0.5 + 0.5 * sin(angle * 2.0 - t * 1.3 + combined * 3.0);
  vec3 ringColor = mix(ember, gold, arcMix);
  if (u_mode > 0.5 && u_mode < 1.5) {
    ringColor = mix(ringColor, emeraldTint, 0.28 + u_volume * 0.35);
  }

  vec3 col = mix(plum * 0.35, ringColor, clamp(outerHalo, 0.0, 1.0));
  col += ringColor * ringCore * (1.05 + u_hover * 0.35 + u_volume * 0.6);
  col += gold * ripple;
  col = mix(col, plum * 0.55, innerVoid * 0.52);

  float edgeFade = smoothstep(1.0, 0.68, r);
  float alpha = clamp((outerHalo + ringCore + ripple) * edgeFade, 0.0, 1.0);

  gl_FragColor = vec4(col * alpha, alpha);
}
`;

export function VoiceOrb({
  size = 280,
  mode = 'idle',
  volume = 0,
  followCursor = true,
  onClick,
  ariaLabel = 'Interactive Voice Orb',
  className = '',
}: VoiceOrbProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const stateRef = useRef({
    hover: 0,
    pulse: 0,
    volume: 0,
    mode,
    tiltX: 0,
    tiltY: 0,
    targetTiltX: 0,
    targetTiltY: 0,
  });
  const [isHovered, setIsHovered] = useState(false);

  useEffect(() => {
    stateRef.current.mode = mode;
  }, [mode]);

  useEffect(() => {
    stateRef.current.volume = volume;
  }, [volume]);

  useEffect(() => {
    stateRef.current.hover = isHovered ? 1 : 0;
  }, [isHovered]);

  useEffect(() => {
    if (!followCursor) return;
    const onMove = (e: PointerEvent) => {
      const cx = window.innerWidth / 2;
      const cy = window.innerHeight / 2;
      stateRef.current.targetTiltX = Math.max(-1, Math.min(1, (e.clientX - cx) / cx));
      stateRef.current.targetTiltY = Math.max(-1, Math.min(1, (e.clientY - cy) / cy));
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, [followCursor]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    canvas.width = Math.round(size * dpr);
    canvas.height = Math.round(size * dpr);

    // Attempt WebGL first
    const gl = canvas.getContext('webgl', {
      alpha: true,
      antialias: true,
      premultipliedAlpha: true,
    });

    let rafId = 0;
    const startTime = performance.now();

    if (gl) {
      const compile = (type: number, src: string) => {
        const shader = gl.createShader(type);
        if (!shader) return null;
        gl.shaderSource(shader, src);
        gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
          gl.deleteShader(shader);
          return null;
        }
        return shader;
      };

      const vs = compile(gl.VERTEX_SHADER, VERT_SRC);
      const fs = compile(gl.FRAGMENT_SHADER, FRAG_SRC);
      const prog = vs && fs ? gl.createProgram() : null;

      if (prog && vs && fs) {
        gl.attachShader(prog, vs);
        gl.attachShader(prog, fs);
        gl.linkProgram(prog);
      }

      if (prog && gl.getProgramParameter(prog, gl.LINK_STATUS)) {
        gl.useProgram(prog);
        const buf = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, buf);
        gl.bufferData(
          gl.ARRAY_BUFFER,
          new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]),
          gl.STATIC_DRAW
        );
        const posLoc = gl.getAttribLocation(prog, 'a_pos');
        gl.enableVertexAttribArray(posLoc);
        gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

        const uTime = gl.getUniformLocation(prog, 'u_time');
        const uHover = gl.getUniformLocation(prog, 'u_hover');
        const uPulse = gl.getUniformLocation(prog, 'u_pulse');
        const uVol = gl.getUniformLocation(prog, 'u_volume');
        const uTilt = gl.getUniformLocation(prog, 'u_tilt');
        const uMode = gl.getUniformLocation(prog, 'u_mode');

        let smoothHover = 0;
        let smoothVol = 0;

        const renderGl = (now: number) => {
          const st = stateRef.current;
          st.pulse = Math.max(0, st.pulse - 0.025);
          smoothHover += (st.hover - smoothHover) * 0.1;
          smoothVol += (st.volume - smoothVol) * 0.22;
          st.tiltX += (st.targetTiltX - st.tiltX) * 0.08;
          st.tiltY += (st.targetTiltY - st.tiltY) * 0.08;

          const elapsed = prefersReduced ? 1.2 : (now - startTime) * 0.001;
          const modeIdx =
            st.mode === 'listening'
              ? 1
              : st.mode === 'speaking'
                ? 2
                : st.mode === 'processing'
                  ? 3
                  : 0;

          gl.viewport(0, 0, canvas.width, canvas.height);
          gl.clearColor(0, 0, 0, 0);
          gl.clear(gl.COLOR_BUFFER_BIT);

          gl.uniform1f(uTime, elapsed);
          gl.uniform1f(uHover, smoothHover);
          gl.uniform1f(uPulse, st.pulse);
          gl.uniform1f(uVol, smoothVol);
          gl.uniform2f(uTilt, st.tiltX, -st.tiltY);
          gl.uniform1f(uMode, modeIdx);

          gl.drawArrays(gl.TRIANGLES, 0, 6);
          if (!prefersReduced) {
            rafId = window.requestAnimationFrame(renderGl);
          }
        };

        rafId = window.requestAnimationFrame(renderGl);
        return () => {
          window.cancelAnimationFrame(rafId);
        };
      }
    }

    // Pure Canvas2D Fallback
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const render2d = (now: number) => {
      const st = stateRef.current;
      st.pulse = Math.max(0, st.pulse - 0.025);
      const t = prefersReduced ? 0 : (now - startTime) * 0.0015;
      const w = canvas.width;
      const h = canvas.height;
      const cx = w / 2 + st.targetTiltX * 8;
      const cy = h / 2 + st.targetTiltY * 8;
      const baseR = w * (0.29 + st.volume * 0.04);

      ctx.clearRect(0, 0, w, h);

      const grad = ctx.createRadialGradient(cx, cy, baseR * 0.55, cx, cy, baseR * 1.35);
      grad.addColorStop(0, 'rgba(22, 15, 29, 0.3)');
      grad.addColorStop(0.55, 'rgba(232, 98, 44, 0.72)');
      grad.addColorStop(0.75, 'rgba(244, 147, 66, 0.52)');
      grad.addColorStop(1, 'rgba(9, 9, 11, 0)');

      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(cx, cy, baseR * 1.35, 0, Math.PI * 2);
      ctx.fill();

      ctx.strokeStyle = st.mode === 'listening' ? '#22C55E' : '#F49342';
      ctx.lineWidth = 2.5 * dpr;
      ctx.beginPath();
      for (let a = 0; a <= Math.PI * 2 + 0.1; a += 0.1) {
        const wobble = Math.sin(a * 3 + t * 2) * (4 + st.volume * 14) * dpr;
        const px = cx + Math.cos(a) * (baseR + wobble);
        const py = cy + Math.sin(a) * (baseR + wobble);
        if (a === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.stroke();

      if (!prefersReduced) {
        rafId = window.requestAnimationFrame(render2d);
      }
    };

    rafId = window.requestAnimationFrame(render2d);
    return () => window.cancelAnimationFrame(rafId);
  }, [size]);

  const handleClick = () => {
    stateRef.current.pulse = 1;
    onClick?.();
  };

  if (onClick) {
    return (
      <button
        type="button"
        onClick={handleClick}
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
        aria-label={ariaLabel}
        data-testid="voice-orb"
        data-orb-mode={mode}
        style={{ width: size, height: size }}
        className={`relative inline-flex items-center justify-center rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E8622C] cursor-pointer transition-transform duration-200 active:scale-[0.97] ${className}`}
      >
        <canvas
          ref={canvasRef}
          style={{ width: size, height: size }}
          className="pointer-events-none block rounded-full"
        />
      </button>
    );
  }

  return (
    <div
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onClick={handleClick}
      data-testid="voice-orb"
      data-orb-mode={mode}
      style={{ width: size, height: size }}
      className={`relative inline-flex items-center justify-center rounded-full ${className}`}
    >
      <canvas
        ref={canvasRef}
        style={{ width: size, height: size }}
        className="pointer-events-none block rounded-full"
      />
    </div>
  );
}
