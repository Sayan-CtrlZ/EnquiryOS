import { useEffect, useRef } from "react";
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  Clock,
  FogExp2,
  Group,
  Line,
  LineBasicMaterial,
  Material,
  PerspectiveCamera,
  Points,
  PointsMaterial,
  Scene,
  WebGLRenderer,
} from "three";

export function ThreeHorizonScene() {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const host = containerRef.current;
    if (!host) return;
    const container = host;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let renderer: WebGLRenderer | null = null;
    try {
      renderer = new WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
    } catch {
      return;
    }

    const width = container.clientWidth || window.innerWidth;
    const height = container.clientHeight || 560;

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    renderer.setSize(width, height);
    renderer.setClearColor(0x000000, 0);
    container.appendChild(renderer.domElement);

    const scene = new Scene();
    scene.fog = new FogExp2(0x000000, 0.048);

    const camera = new PerspectiveCamera(46, width / height, 0.1, 100);
    camera.position.set(0, 2.35, 8.2);
    camera.lookAt(0, 0.25, -4);

    // Build symmetrical swept ridge lines inspired by monochrome 3D horizon terrain
    const rows = 44;
    const cols = 90;
    const xSpan = 34;
    const zStart = 4.5;
    const zEnd = -18.5;

    const lineGroup = new Group();
    const rowLines: Array<{
      geometry: BufferGeometry;
      positions: Float32Array;
      colors: Float32Array;
      z: number;
      rowNorm: number;
    }> = [];

    for (let r = 0; r < rows; r++) {
      const rowNorm = r / (rows - 1);
      const z = zStart + (zEnd - zStart) * rowNorm;
      const positions = new Float32Array(cols * 3);
      const colors = new Float32Array(cols * 3);

      for (let c = 0; c < cols; c++) {
        const colNorm = c / (cols - 1);
        const x = (colNorm - 0.5) * xSpan;
        positions[c * 3] = x;
        positions[c * 3 + 1] = 0;
        positions[c * 3 + 2] = z;

        colors[c * 3] = 0.2;
        colors[c * 3 + 1] = 0.2;
        colors[c * 3 + 2] = 0.22;
      }

      const geometry = new BufferGeometry();
      geometry.setAttribute("position", new BufferAttribute(positions, 3));
      geometry.setAttribute("color", new BufferAttribute(colors, 3));

      const material = new LineBasicMaterial({
        vertexColors: true,
        transparent: true,
        opacity: 0.85,
      });

      const line = new Line(geometry, material);
      lineGroup.add(line);
      rowLines.push({ geometry, positions, colors, z, rowNorm });
    }
    scene.add(lineGroup);

    // Rising subtle light particles inside the central beam
    const particleCount = 90;
    const particlePositions = new Float32Array(particleCount * 3);
    const particleSpeeds = new Float32Array(particleCount);
    for (let i = 0; i < particleCount; i++) {
      particlePositions[i * 3] = (Math.random() - 0.5) * 8.5;
      particlePositions[i * 3 + 1] = Math.random() * 6.5 - 0.5;
      particlePositions[i * 3 + 2] = (Math.random() - 0.5) * 10 - 2.5;
      particleSpeeds[i] = 0.18 + Math.random() * 0.35;
    }
    const particleGeo = new BufferGeometry();
    particleGeo.setAttribute(
      "position",
      new BufferAttribute(particlePositions, 3),
    );
    const particleMat = new PointsMaterial({
      color: 0xffffff,
      size: 0.045,
      transparent: true,
      opacity: 0.42,
      blending: AdditiveBlending,
      depthWrite: false,
    });
    const particles = new Points(particleGeo, particleMat);
    scene.add(particles);

    const pointer = { x: 0, y: 0, targetX: 0, targetY: 0 };

    function updateWave(elapsed: number) {
      for (let r = 0; r < rowLines.length; r++) {
        const row = rowLines[r];
        const { positions, colors, z, rowNorm } = row;
        const depthFade = 1 - Math.pow(rowNorm, 1.35) * 0.78;

        for (let c = 0; c < cols; c++) {
          const idx = c * 3;
          const x = positions[idx];
          const absX = Math.abs(x);

          // Curved valley wings rising cleanly on left & right
          const wingRise = Math.pow(absX / 11.2, 1.92) * 3.15;
          const centerRidge = Math.exp(-(x * x) / 3.4) * 0.18;
          const wave =
            Math.sin(x * 0.42 + elapsed * 0.7 + z * 0.25) * 0.13 +
            Math.cos(z * 0.52 - elapsed * 0.95) * 0.11;

          const y = wingRise + centerRidge + wave - 1.45;
          positions[idx + 1] = y;

          const centerGlow = Math.exp(-(x * x) / 28);
          const wingSheen = Math.min(1, Math.pow(absX / 14, 1.6)) * 0.36;
          const brightness =
            (0.14 + centerGlow * 0.64 + wingSheen) * depthFade;

          colors[idx] = brightness;
          colors[idx + 1] = brightness;
          colors[idx + 2] = Math.min(1, brightness * 1.04);
        }

        row.geometry.attributes.position.needsUpdate = true;
        row.geometry.attributes.color.needsUpdate = true;
      }
    }

    function handlePointerMove(e: PointerEvent) {
      const rect = container.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      pointer.targetX = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
      pointer.targetY = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
    }

    function handleResize() {
      if (!container || !renderer) return;
      const nextW = container.clientWidth || window.innerWidth;
      const nextH = container.clientHeight || 560;
      camera.aspect = nextW / nextH;
      camera.updateProjectionMatrix();
      renderer.setSize(nextW, nextH);
    }

    window.addEventListener("pointermove", handlePointerMove, { passive: true });
    window.addEventListener("resize", handleResize);

    const clock = new Clock();
    let frameId = 0;
    let isInView = true;

    updateWave(0);
    renderer.render(scene, camera);

    function animate() {
      if (!isInView) {
        frameId = 0;
        return;
      }
      frameId = window.requestAnimationFrame(animate);
      const dt = Math.min(clock.getDelta(), 0.05);
      const elapsed = clock.elapsedTime;

      updateWave(elapsed);

      const posAttr = particleGeo.attributes.position as BufferAttribute;
      for (let i = 0; i < particleCount; i++) {
        let py = posAttr.getY(i) + particleSpeeds[i] * dt;
        if (py > 5.8) py = -0.6;
        posAttr.setY(i, py);
      }
      posAttr.needsUpdate = true;

      pointer.x += (pointer.targetX - pointer.x) * 0.04;
      pointer.y += (pointer.targetY - pointer.y) * 0.04;
      camera.position.x = pointer.x * 0.48;
      camera.position.y = 2.35 - pointer.y * 0.18;
      camera.lookAt(0, 0.25, -4);

      renderer?.render(scene, camera);
    }

    const observer =
      typeof IntersectionObserver !== "undefined"
        ? new IntersectionObserver(
            (entries) => {
              const visible = entries.some((entry) => entry.isIntersecting);
              if (visible === isInView) return;
              isInView = visible;
              if (visible && !prefersReducedMotion && !frameId) {
                clock.getDelta();
                frameId = window.requestAnimationFrame(animate);
              } else if (!visible && frameId) {
                window.cancelAnimationFrame(frameId);
                frameId = 0;
              }
            },
            { threshold: 0.02 },
          )
        : null;
    observer?.observe(container);

    if (!prefersReducedMotion) {
      frameId = window.requestAnimationFrame(animate);
    }

    return () => {
      observer?.disconnect();
      window.cancelAnimationFrame(frameId);
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("resize", handleResize);

      for (const row of rowLines) {
        row.geometry.dispose();
      }
      lineGroup.children.forEach((child) => {
        if (child instanceof Line && child.material instanceof Material) {
          child.material.dispose();
        }
      });
      particleGeo.dispose();
      particleMat.dispose();
      if (renderer) {
        renderer.dispose();
        if (renderer.domElement.parentNode === container) {
          container.removeChild(renderer.domElement);
        }
      }
    };
  }, []);

  return (
    <div
      ref={containerRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 overflow-hidden"
    />
  );
}
