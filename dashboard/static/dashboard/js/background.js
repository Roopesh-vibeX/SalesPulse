(function () {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const strong = (document.body.dataset.bg || "app") === "login";
  const alpha = strong ? 1 : 0.45;           // dashboard version is much fainter

  const NEON = [57, 255, 136];
  const MOSS = [109, 191, 99];

  const canvas = document.createElement("canvas");
  canvas.className = "bg-canvas";
  document.body.prepend(canvas);
  const ctx = canvas.getContext("2d");

  let w = 0, h = 0, particles = [];

  function makeParticle() {
    return {
      x: Math.random() * w,
      y: Math.random() * h,
      vx: (Math.random() - 0.5) * 0.25,
      vy: (Math.random() - 0.5) * 0.25,
      r: Math.random() * 1.6 + 0.6,
      c: Math.random() < 0.3 ? NEON : MOSS,
      phase: Math.random() * Math.PI * 2,
    };
  }

  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth;
    h = window.innerHeight;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const target = Math.round((w * h) / (strong ? 14000 : 32000));
    const count = Math.min(target, strong ? 110 : 48);
    particles = Array.from({ length: count }, makeParticle);

    if (reduceMotion) frame(2500);            // still image only
  }

  // ---- heartbeat shape (a sum of small bell curves) ----
  const gauss = (x, mu, s) => Math.exp(-((x - mu) * (x - mu)) / (2 * s * s));
  function beat(d) {
    return (
      -9 * gauss(d, -48, 14) +    // P wave
      -46 * gauss(d, 0, 4) +      // sharp spike
      16 * gauss(d, 9, 5) +       // dip after the spike
      -13 * gauss(d, 62, 18)      // T wave
    );
  }

  function drawPulse(t) {
    const y0 = h * 0.8;
    const period = 420;
    const trail = 360;
    const head = ((t / 9) % (w + trail + 200)) - 100;
    const step = 4;

    ctx.lineWidth = 1.6;
    ctx.lineCap = "round";

    let prevX = null, prevY = null;
    for (let x = Math.max(0, head - trail); x <= Math.min(w, head); x += step) {
      const local = (((x % period) + period) % period) - period / 2;
      const y = y0 + beat(local);
      if (prevX !== null) {
        const a = 1 - (head - x) / trail;                 // fades out behind the head
        ctx.strokeStyle = `rgba(57,255,136,${(a * 0.55).toFixed(3)})`;
        ctx.beginPath();
        ctx.moveTo(prevX, prevY);
        ctx.lineTo(x, y);
        ctx.stroke();
      }
      prevX = x;
      prevY = y;
    }

    if (head >= 0 && head <= w) {                         // glowing head dot
      const local = (((head % period) + period) % period) - period / 2;
      const hy = y0 + beat(local);
      const g = ctx.createRadialGradient(head, hy, 0, head, hy, 14);
      g.addColorStop(0, "rgba(57,255,136,0.9)");
      g.addColorStop(1, "rgba(57,255,136,0)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(head, hy, 14, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  function frame(t) {
    ctx.clearRect(0, 0, w, h);

    // slow drifting glow
    const gx = w * (0.5 + 0.18 * Math.sin(t / 5000));
    const gy = h * (0.45 + 0.12 * Math.cos(t / 6500));
    const glow = ctx.createRadialGradient(gx, gy, 0, gx, gy, Math.max(w, h) * 0.55);
    glow.addColorStop(0, `rgba(57,255,136,${0.09 * alpha})`);
    glow.addColorStop(1, "rgba(57,255,136,0)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, w, h);

    // move + draw particles
    for (const p of particles) {
      if (!reduceMotion) {
        p.x += p.vx;
        p.y += p.vy;
      }
      if (p.x < -10) p.x = w + 10; else if (p.x > w + 10) p.x = -10;
      if (p.y < -10) p.y = h + 10; else if (p.y > h + 10) p.y = -10;

      const twinkle = 0.55 + 0.45 * Math.sin(t / 900 + p.phase);
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${p.c[0]},${p.c[1]},${p.c[2]},${(0.75 * twinkle * alpha).toFixed(3)})`;
      ctx.fill();
    }

    // lines between nearby particles
    const maxD = strong ? 130 : 110;
    ctx.lineWidth = 1;
    for (let i = 0; i < particles.length; i++) {
      for (let j = i + 1; j < particles.length; j++) {
        const dx = particles[i].x - particles[j].x;
        const dy = particles[i].y - particles[j].y;
        const d2 = dx * dx + dy * dy;
        if (d2 < maxD * maxD) {
          const o = (1 - Math.sqrt(d2) / maxD) * 0.22 * alpha;
          ctx.strokeStyle = `rgba(109,191,99,${o.toFixed(3)})`;
          ctx.beginPath();
          ctx.moveTo(particles[i].x, particles[i].y);
          ctx.lineTo(particles[j].x, particles[j].y);
          ctx.stroke();
        }
      }
    }

    if (strong) drawPulse(t);
  }

  function loop(t) {
    frame(t);
    requestAnimationFrame(loop);
  }

  window.addEventListener("resize", resize);
  resize();
  if (!reduceMotion) requestAnimationFrame(loop);
})();