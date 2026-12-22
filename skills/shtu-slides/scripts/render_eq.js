#!/usr/bin/env node
/**
 * Render LaTeX to SVG paths and a matching transparent PNG fallback for slides.
 *
 * Dependencies (install in project or global NODE_PATH):
 *   npm install mathjax-full @resvg/resvg-js
 *
 * Usage:
 *   node render_eq.js --latex "\\frac{1}{N}\\sum_{i=1}^N \\color{#A60003}{x_i}" --out eq1.png
 *   node render_eq.js --batch equations.json
 *     (where equations.json is [{"latex": "...", "out": "eq1.png", "color": "#1A1A1A", "display": true}])
 */

'use strict';

const fs = require('fs');
const path = require('path');

function printHelp() {
  console.log(
    [
      'Usage:',
      '  node render_eq.js --latex "<TeX>" --out <path.png> [--svg <path.svg>] [--color "#1A1A1A"] [--inline] [--pad 120] [--scale 0.085] [--supersample 2]',
      '  node render_eq.js --batch <jobs.json>',
    ].join('\n')
  );
}

function parseArgs(argv) {
  const args = {
    latex: '',
    out: '',
    batch: '',
    color: '#1A1A1A',
    display: true,
    pad: 120,
    scale: 0.085,
    supersample: 2,
    help: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '-h' || k === '--help') {
      args.help = true;
    } else if (k === '--latex') {
      args.latex = argv[++i] || '';
    } else if (k === '--out') {
      args.out = argv[++i] || '';
    } else if (k === '--svg') {
      args.svg = argv[++i] || '';
    } else if (k === '--batch') {
      args.batch = argv[++i] || '';
    } else if (k === '--color') {
      args.color = argv[++i] || '#1A1A1A';
    } else if (k === '--inline') {
      args.display = false;
    } else if (k === '--pad') {
      args.pad = Number(argv[++i]);
    } else if (k === '--scale') {
      args.scale = Number(argv[++i]);
    } else if (k === '--supersample') {
      args.supersample = Number(argv[++i]);
    }
  }
  return args;
}

function loadRenderer() {
  try {
    const { mathjax } = require('mathjax-full/js/mathjax.js');
    const { TeX } = require('mathjax-full/js/input/tex.js');
    const { SVG } = require('mathjax-full/js/output/svg.js');
    const { liteAdaptor } = require('mathjax-full/js/adaptors/liteAdaptor.js');
    const { RegisterHTMLHandler } = require('mathjax-full/js/handlers/html.js');
    const { AllPackages } = require('mathjax-full/js/input/tex/AllPackages.js');
    const { Resvg } = require('@resvg/resvg-js');

    const adaptor = liteAdaptor();
    RegisterHTMLHandler(adaptor);
    const html = mathjax.document('', {
      InputJax: new TeX({ packages: AllPackages }),
      OutputJax: new SVG({ fontCache: 'none' }),
    });

    return function renderEqPng(latex, opts = {}) {
      const colorHex = opts.color || '#1A1A1A';
      const display = opts.display !== false;
      const pad = Number.isFinite(opts.pad) ? opts.pad : 120;
      const scale = Number.isFinite(opts.scale) ? opts.scale : 0.085;
      const supersample = Number.isFinite(opts.supersample) ? opts.supersample : 2;

      let svg = adaptor
        .innerHTML(html.convert(latex, { display }))
        .replace(/currentColor/g, colorHex);
      if (svg.includes('data-mjx-error') || svg.includes('data-mml-node="merror"')) {
        throw new Error('Invalid TeX expression: ' + latex);
      }
      const vbMatch = svg.match(/viewBox="([^"]+)"/);
      if (!vbMatch) {
        throw new Error('MathJax SVG output missing viewBox attribute.');
      }
      const [x, y, w, h] = vbMatch[1].split(/\s+/).map(Number);
      const pxW = Math.max(40, Math.round((w + 2 * pad) * scale));
      const pxH = Math.max(40, Math.round((h + 2 * pad) * scale));
      svg = svg
        .replace(/viewBox="[^"]+"/, `viewBox="${x - pad} ${y - pad} ${w + 2 * pad} ${h + 2 * pad}"`)
        .replace(/width="[^"]+"/, `width="${pxW}"`)
        .replace(/height="[^"]+"/, `height="${pxH}"`)
        .replace(/style="[^"]*"/, '');

      const pngBuf = new Resvg(svg, {
        fitTo: { mode: 'width', value: Math.round(pxW * supersample) },
      })
        .render()
        .asPng();
      const outW = pngBuf.readUInt32BE(16);
      const outH = pngBuf.readUInt32BE(20);
      return { svg, pngBuf, width: outW, height: outH };
    };
  } catch (err) {
    console.log(
      JSON.stringify(
        {
          ok: false,
          error: 'Missing Node.js math rendering dependencies (`mathjax-full` and `@resvg/resvg-js`).',
          detail: String(err && err.message ? err.message : err),
          install_hint: 'npm install mathjax-full @resvg/resvg-js',
        },
        null,
        2
      )
    );
    process.exit(2);
  }
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help || (!args.batch && (!args.latex || !args.out))) {
    printHelp();
    process.exit(args.help ? 0 : 1);
  }

  const renderEqPng = loadRenderer();
  const jobs = args.batch
    ? JSON.parse(fs.readFileSync(args.batch, 'utf8'))
    : [
        {
          latex: args.latex,
          out: args.out,
          svg: args.svg,
          color: args.color,
          display: args.display,
          pad: args.pad,
          scale: args.scale,
          supersample: args.supersample,
        },
      ];

  const results = [];
  for (const job of jobs) {
    const outPath = path.resolve(job.out);
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    const { svg, pngBuf, width, height } = renderEqPng(job.latex, {
      color: job.color || args.color,
      display: job.display !== undefined ? job.display : args.display,
      pad: job.pad !== undefined ? job.pad : args.pad,
      scale: job.scale !== undefined ? job.scale : args.scale,
      supersample: job.supersample !== undefined ? job.supersample : args.supersample,
    });
    if (job.svg) {
      const svgPath = path.resolve(job.svg);
      if (outPath === svgPath) throw new Error('SVG and PNG need distinct output paths.');
      fs.mkdirSync(path.dirname(svgPath), { recursive: true });
      fs.writeFileSync(svgPath, svg);
    }
    fs.writeFileSync(outPath, pngBuf);
    results.push({
      out: outPath,
      svg: job.svg && path.resolve(job.svg),
      width,
      height,
      aspect_ratio: Number((width / height).toFixed(4)),
    });
  }

  console.log(JSON.stringify({ ok: true, count: results.length, items: results }, null, 2));
}

main();
