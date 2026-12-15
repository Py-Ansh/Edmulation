/**
 * Inline simulation helper toolkit for generated interactive pages.
 * Exposes globals: setupCanvas, rk4, drawAxes, buildSliders, createLinePlot, SimHelpers.
 */
(function (globalScope) {
  "use strict";

  function resolveElement(elOrId) {
    if (!elOrId) return null;
    if (typeof elOrId === "string") {
      return document.getElementById(elOrId) || document.querySelector(elOrId);
    }
    return elOrId;
  }

  function setupCanvas(canvasOrId, opts) {
    var options = opts || {};
    var canvas = resolveElement(canvasOrId);
    if (!canvas) {
      throw new Error("setupCanvas: canvas element not found");
    }
    var ctx = canvas.getContext("2d");
    var state = { width: 0, height: 0, dpr: 1 };

    function resize() {
      var dpr = Math.min(globalScope.devicePixelRatio || 1, 2);
      var rect = canvas.getBoundingClientRect ? canvas.getBoundingClientRect() : { width: 0, height: 0 };
      var width = Math.max(1, Math.round(rect.width || canvas.clientWidth || options.width || 640));
      var height = Math.max(1, Math.round(rect.height || canvas.clientHeight || options.height || 380));
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      state.width = width;
      state.height = height;
      state.dpr = dpr;
      return state;
    }

    resize();

    return {
      canvas: canvas,
      ctx: ctx,
      get width() { return state.width; },
      get height() { return state.height; },
      get dpr() { return state.dpr; },
      resize: resize,
      clear: function (bgColor) {
        if (bgColor) {
          ctx.fillStyle = bgColor;
          ctx.fillRect(0, 0, state.width, state.height);
        } else {
          ctx.clearRect(0, 0, state.width, state.height);
        }
      },
    };
  }

  /**
   * 4th-order Runge-Kutta integrator for fixed time step `dt`.
   * @param {number[]} state - Current state vector (not mutated).
   * @param {number} dt - Fixed step size.
   * @param {(s: number[], t: number) => number[]} derivFn - Derivative function ds/dt.
   * @param {number} [t=0] - Current simulation time.
   * @returns {number[]} Next state vector.
   */
  function rk4(state, dt, derivFn, t) {
    if (!Array.isArray(state) || state.length === 0) {
      throw new Error("rk4: state must be a non-empty array");
    }
    var time = typeof t === "number" ? t : 0;
    var n = state.length;
    var k1 = derivFn(state, time);

    var s2 = new Array(n);
    for (var i = 0; i < n; i++) s2[i] = state[i] + 0.5 * dt * k1[i];
    var k2 = derivFn(s2, time + 0.5 * dt);

    var s3 = new Array(n);
    for (var j = 0; j < n; j++) s3[j] = state[j] + 0.5 * dt * k2[j];
    var k3 = derivFn(s3, time + 0.5 * dt);

    var s4 = new Array(n);
    for (var m = 0; m < n; m++) s4[m] = state[m] + dt * k3[m];
    var k4 = derivFn(s4, time + dt);

    var next = new Array(n);
    for (var idx = 0; idx < n; idx++) {
      next[idx] = state[idx] + (dt / 6) * (k1[idx] + 2 * k2[idx] + 2 * k3[idx] + k4[idx]);
    }
    return next;
  }

  /**
   * Draw gridlines and axes for a world-coordinate box and return coordinate mappers.
   */
  function drawAxes(ctx, opts) {
    var o = opts || {};
    var width = o.width || 640;
    var height = o.height || 380;
    var pad = typeof o.padding === "number" ? o.padding : 44;
    var xMin = typeof o.xMin === "number" ? o.xMin : 0;
    var xMax = typeof o.xMax === "number" ? o.xMax : 10;
    var yMin = typeof o.yMin === "number" ? o.yMin : 0;
    var yMax = typeof o.yMax === "number" ? o.yMax : 10;
    var ticks = o.ticks || 5;

    var plotW = Math.max(1, width - pad * 2);
    var plotH = Math.max(1, height - pad * 2);

    function toPxX(x) {
      return pad + ((x - xMin) / (xMax - xMin || 1)) * plotW;
    }
    function toPxY(y) {
      return height - pad - ((y - yMin) / (yMax - yMin || 1)) * plotH;
    }
    function toWorldX(px) {
      return xMin + ((px - pad) / plotW) * (xMax - xMin);
    }
    function toWorldY(py) {
      return yMin + ((height - pad - py) / plotH) * (yMax - yMin);
    }

    if (ctx) {
      ctx.save();
      ctx.lineWidth = 1;
      ctx.font = "11px system-ui, -apple-system, sans-serif";

      for (var i = 0; i <= ticks; i++) {
        var frac = i / ticks;
        var xv = xMin + frac * (xMax - xMin);
        var px = toPxX(xv);
        ctx.strokeStyle = "#e2e8f0";
        ctx.beginPath();
        ctx.moveTo(px, pad);
        ctx.lineTo(px, height - pad);
        ctx.stroke();

        ctx.fillStyle = "#64748b";
        ctx.textAlign = "center";
        ctx.fillText(Number(xv.toFixed(2)).toString(), px, height - pad + 16);

        var yv = yMin + frac * (yMax - yMin);
        var py = toPxY(yv);
        ctx.strokeStyle = "#e2e8f0";
        ctx.beginPath();
        ctx.moveTo(pad, py);
        ctx.lineTo(width - pad, py);
        ctx.stroke();

        ctx.fillStyle = "#64748b";
        ctx.textAlign = "right";
        ctx.fillText(Number(yv.toFixed(2)).toString(), pad - 6, py + 4);
      }

      ctx.strokeStyle = "#334155";
      ctx.lineWidth = 1.5;
      var axisY = (yMin <= 0 && yMax >= 0) ? toPxY(0) : (height - pad);
      var axisX = (xMin <= 0 && xMax >= 0) ? toPxX(0) : pad;
      ctx.beginPath();
      ctx.moveTo(pad, axisY);
      ctx.lineTo(width - pad, axisY);
      ctx.moveTo(axisX, pad);
      ctx.lineTo(axisX, height - pad);
      ctx.stroke();

      ctx.fillStyle = "#0f172a";
      ctx.font = "12px system-ui, -apple-system, sans-serif";
      if (o.xLabel) {
        ctx.textAlign = "center";
        ctx.fillText(o.xLabel, pad + plotW / 2, height - 8);
      }
      if (o.yLabel) {
        ctx.save();
        ctx.translate(14, pad + plotH / 2);
        ctx.rotate(-Math.PI / 2);
        ctx.textAlign = "center";
        ctx.fillText(o.yLabel, 0, 0);
        ctx.restore();
      }
      ctx.restore();
    }

    return { toPxX: toPxX, toPxY: toPxY, toWorldX: toWorldX, toWorldY: toWorldY };
  }

  /**
   * Build labeled parameter sliders with live unit readouts inside `containerOrId`.
   */
  function buildSliders(containerOrId, specs, onChange) {
    var container = resolveElement(containerOrId);
    if (!container) {
      throw new Error("buildSliders: container not found");
    }
    container.innerHTML = "";
    var values = {};
    var defaults = {};
    var inputs = {};
    var readouts = {};

    (specs || []).forEach(function (spec) {
      var key = spec.key || spec.symbol || spec.name;
      var initVal = typeof spec.default === "number" ? spec.default : Number(spec.value || spec.min || 0);
      var step = spec.step || (spec.max - spec.min) / 100 || 0.01;
      values[key] = initVal;
      defaults[key] = initVal;

      var row = document.createElement("div");
      row.className = "sim-slider-row";
      row.style.cssText = "display:flex;flex-direction:column;gap:4px;margin-bottom:10px;";

      var header = document.createElement("div");
      header.style.cssText = "display:flex;justify-content:space-between;font-size:13px;font-weight:500;";

      var label = document.createElement("label");
      label.textContent = (spec.name || key) + (spec.symbol ? " (" + spec.symbol + ")" : "");

      var valSpan = document.createElement("span");
      valSpan.style.cssText = "font-variant-numeric:tabular-nums;color:#0f172a;";
      var unitText = spec.unit ? " " + spec.unit : "";
      valSpan.textContent = Number(initVal.toFixed(4)) + unitText;

      var input = document.createElement("input");
      input.type = "range";
      input.min = String(spec.min);
      input.max = String(spec.max);
      input.step = String(step);
      input.value = String(initVal);
      input.setAttribute("aria-label", label.textContent);

      input.addEventListener("input", function () {
        var v = parseFloat(input.value);
        values[key] = v;
        valSpan.textContent = Number(v.toFixed(4)) + unitText;
        if (typeof onChange === "function") {
          onChange(Object.assign({}, values), key);
        }
      });

      header.appendChild(label);
      header.appendChild(valSpan);
      row.appendChild(header);
      row.appendChild(input);
      container.appendChild(row);

      inputs[key] = input;
      readouts[key] = { el: valSpan, unit: unitText };
    });

    return {
      values: values,
      set: function (key, val) {
        if (!(key in values)) return;
        values[key] = val;
        inputs[key].value = String(val);
        readouts[key].el.textContent = Number(Number(val).toFixed(4)) + readouts[key].unit;
      },
      reset: function () {
        Object.keys(defaults).forEach(function (k) {
          var v = defaults[k];
          values[k] = v;
          inputs[k].value = String(v);
          readouts[k].el.textContent = Number(v.toFixed(4)) + readouts[k].unit;
        });
        if (typeof onChange === "function") {
          onChange(Object.assign({}, values), null);
        }
      },
    };
  }

  /**
   * Lightweight live line-plot wrapper using Chart.js (with simple 2D fallback).
   */
  function createLinePlot(canvasOrId, opts) {
    var o = opts || {};
    var canvas = resolveElement(canvasOrId);
    if (!canvas) {
      throw new Error("createLinePlot: canvas element not found");
    }
    var maxPoints = o.maxPoints || 300;
    var series = (o.datasets || [{ label: o.yLabel || "Value", color: "#2563eb" }]).map(function (d, i) {
      var palette = ["#2563eb", "#dc2626", "#16a34a", "#9333ea"];
      return {
        label: d.label || ("Series " + (i + 1)),
        data: [],
        borderColor: d.color || palette[i % palette.length],
        borderWidth: 2,
        pointRadius: 0,
        tension: 0.15,
      };
    });

    var chart = null;
    if (typeof globalScope.Chart !== "undefined") {
      chart = new globalScope.Chart(canvas.getContext("2d"), {
        type: "line",
        data: { labels: [], datasets: series },
        options: {
          animation: false,
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            x: { title: { display: Boolean(o.xLabel), text: o.xLabel || "" } },
            y: { title: { display: Boolean(o.yLabel), text: o.yLabel || "" } },
          },
        },
      });
    }

    return {
      chart: chart,
      push: function (xVal, yVals) {
        var ys = Array.isArray(yVals) ? yVals : [yVals];
        var label = typeof xVal === "number" ? xVal.toFixed(2) : String(xVal);
        if (chart) {
          chart.data.labels.push(label);
          if (chart.data.labels.length > maxPoints) chart.data.labels.shift();
          ys.forEach(function (val, idx) {
            if (chart.data.datasets[idx]) {
              chart.data.datasets[idx].data.push(val);
              if (chart.data.datasets[idx].data.length > maxPoints) {
                chart.data.datasets[idx].data.shift();
              }
            }
          });
          chart.update("none");
        }
      },
      reset: function () {
        if (chart) {
          chart.data.labels.length = 0;
          chart.data.datasets.forEach(function (ds) { ds.data.length = 0; });
          chart.update("none");
        }
      },
    };
  }

  var api = {
    setupCanvas: setupCanvas,
    rk4: rk4,
    drawAxes: drawAxes,
    buildSliders: buildSliders,
    createLinePlot: createLinePlot,
  };

  globalScope.SimHelpers = api;
  globalScope.setupCanvas = setupCanvas;
  globalScope.rk4 = rk4;
  globalScope.drawAxes = drawAxes;
  globalScope.buildSliders = buildSliders;
  globalScope.createLinePlot = createLinePlot;

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof window !== "undefined" ? window : globalThis);

