const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

// ─────────────────────────────────────────────
//  ⚙️  CONFIGURE TIMING HERE
//  Set how many seconds each image stays on screen
// ─────────────────────────────────────────────
const SECONDS_PER_SLIDE = 1;   // ← change this (e.g. 2, 3, 5 ...)
// ─────────────────────────────────────────────

const ADVANCE_MS = SECONDS_PER_SLIDE * 1000;
const IMAGE_DIR = __dirname;
const OUTPUT_FILE = path.join(IMAGE_DIR, "Camera Feed 2 Linda.pptx");

// Collect all PNG images, sorted
const images = fs.readdirSync(IMAGE_DIR)
  .filter(f => f.toLowerCase().endsWith(".png"))
  .sort()
  .map(f => path.join(IMAGE_DIR, f));

console.log(`Found ${images.length} images — ${SECONDS_PER_SLIDE}s per slide`);

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9";
pres.title = "Camera Feed 2 Linda";

// ── Title / boot screen slide ─────────────────
const titleSlide = pres.addSlide();
titleSlide.background = { color: "0A0A0A" };

// Scan-line texture overlay (thin repeating stripes via stacked shapes)
for (let i = 0; i < 56; i++) {
  titleSlide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: i * 0.1, w: 10, h: 0.04,
    fill: { color: "111111", transparency: 80 },
    line: { color: "111111", width: 0 }
  });
}

// Green corner brackets
const bracketColor = "00FF41";
const bracketOpts = { fill: { color: bracketColor }, line: { color: bracketColor, width: 0 } };
// top-left
titleSlide.addShape(pres.shapes.RECTANGLE, { x: 0.3, y: 0.25, w: 0.35, h: 0.04, ...bracketOpts });
titleSlide.addShape(pres.shapes.RECTANGLE, { x: 0.3, y: 0.25, w: 0.04, h: 0.25, ...bracketOpts });
// top-right
titleSlide.addShape(pres.shapes.RECTANGLE, { x: 9.35, y: 0.25, w: 0.35, h: 0.04, ...bracketOpts });
titleSlide.addShape(pres.shapes.RECTANGLE, { x: 9.66, y: 0.25, w: 0.04, h: 0.25, ...bracketOpts });
// bottom-left
titleSlide.addShape(pres.shapes.RECTANGLE, { x: 0.3, y: 5.33, w: 0.35, h: 0.04, ...bracketOpts });
titleSlide.addShape(pres.shapes.RECTANGLE, { x: 0.3, y: 5.1, w: 0.04, h: 0.27, ...bracketOpts });
// bottom-right
titleSlide.addShape(pres.shapes.RECTANGLE, { x: 9.35, y: 5.33, w: 0.35, h: 0.04, ...bracketOpts });
titleSlide.addShape(pres.shapes.RECTANGLE, { x: 9.66, y: 5.1, w: 0.04, h: 0.27, ...bracketOpts });

// REC dot
titleSlide.addShape(pres.shapes.OVAL, {
  x: 0.38, y: 0.68, w: 0.18, h: 0.18,
  fill: { color: "FF2222" }, line: { color: "FF2222", width: 0 }
});
titleSlide.addText("● REC", {
  x: 0.3, y: 0.62, w: 1.2, h: 0.25,
  fontSize: 10, fontFace: "Consolas", color: "FF2222", bold: true, margin: 0
});

// Camera ID top-right
titleSlide.addText("CAM-02  /  LINDA", {
  x: 7.5, y: 0.62, w: 2.2, h: 0.25,
  fontSize: 10, fontFace: "Consolas", color: "00FF41", align: "right", margin: 0
});

// Main title
titleSlide.addText("CAMERA FEED 2", {
  x: 0.5, y: 1.5, w: 9, h: 1.1,
  fontSize: 64, fontFace: "Consolas", color: "00FF41", bold: true,
  align: "center", margin: 0
});
titleSlide.addText("LINDA", {
  x: 0.5, y: 2.55, w: 9, h: 0.9,
  fontSize: 64, fontFace: "Consolas", color: "00FF41", bold: true,
  align: "center", margin: 0
});

// Subtitle / status line
titleSlide.addText("WAREHOUSE MONITORING SYSTEM  —  LIVE FEED", {
  x: 0.5, y: 3.55, w: 9, h: 0.35,
  fontSize: 14, fontFace: "Consolas", color: "00AA2E", align: "center",
  charSpacing: 3, margin: 0
});

// Bottom status bar
titleSlide.addShape(pres.shapes.RECTANGLE, {
  x: 0, y: 5.1, w: 10, h: 0.525,
  fill: { color: "00FF41", transparency: 88 }, line: { color: "00FF41", width: 0 }
});
titleSlide.addText(
  `INITIALIZING  •  ${images.length} FRAMES  •  ${SECONDS_PER_SLIDE}s INTERVAL  •  AUTO-ADVANCE ON`,
  {
    x: 0.3, y: 5.15, w: 9.4, h: 0.4,
    fontSize: 10, fontFace: "Consolas", color: "00FF41", align: "center", margin: 0
  }
);

titleSlide.transition = { type: "none", advTm: 3000 };  // title stays 3s

// ── One slide per image ───────────────────────
images.forEach((imgPath, idx) => {
  const slide = pres.addSlide();
  slide.background = { color: "000000" };

  // Full-bleed image (cover mode)
  slide.addImage({
    path: imgPath,
    x: 0, y: 0, w: 10, h: 5.625,
    sizing: { type: "cover", w: 10, h: 5.625 }
  });

  // Subtle dark vignette top strip for HUD
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: 10, h: 0.48,
    fill: { color: "000000", transparency: 35 },
    line: { color: "000000", width: 0 }
  });

  // REC indicator
  slide.addShape(pres.shapes.OVAL, {
    x: 0.2, y: 0.12, w: 0.14, h: 0.14,
    fill: { color: "FF2222" }, line: { color: "FF2222", width: 0 }
  });
  slide.addText("REC", {
    x: 0.38, y: 0.1, w: 0.5, h: 0.2,
    fontSize: 9, fontFace: "Consolas", color: "FF2222", bold: true, margin: 0
  });

  // Camera label
  slide.addText("CAM-02  LINDA", {
    x: 0, y: 0.1, w: 9.7, h: 0.2,
    fontSize: 9, fontFace: "Consolas", color: "00FF41",
    align: "right", margin: 0
  });

  // Frame counter
  slide.addText(`FRAME ${String(idx + 1).padStart(3, "0")} / ${String(images.length).padStart(3, "0")}`, {
    x: 0, y: 0.28, w: 9.7, h: 0.16,
    fontSize: 8, fontFace: "Consolas", color: "00BB33",
    align: "right", margin: 0
  });

  // Auto-advance
  slide.transition = { type: "none", advTm: ADVANCE_MS };
});

pres.writeFile({ fileName: OUTPUT_FILE }).then(() => {
  // Patch slide transition timing directly in PPTX XML (pptxgenjs transition support is unreliable)
  const { execSync } = require("child_process");
  const patchScript = `
import sys
from pptx import Presentation
from lxml import etree

prs = Presentation(r'${OUTPUT_FILE}')
ns = 'http://schemas.openxmlformats.org/presentationml/2006/main'

for i, slide in enumerate(prs.slides):
    adv_ms = 3000 if i == 0 else ${ADVANCE_MS}
    existing = slide._element.find(f'{{{ns}}}transition')
    if existing is not None:
        slide._element.remove(existing)
    trans = slide._element.makeelement(f'{{{ns}}}transition', {})
    trans.set('advClick', '0')
    trans.set('advTm', str(adv_ms))
    slide._element.append(trans)

prs.save(r'${OUTPUT_FILE}')
print(f'Patched {len(prs.slides)} slides @ ${SECONDS_PER_SLIDE}s each')
`.replace(/'/g, "'");

  try {
    execSync(`python3 -c "${patchScript.replace(/"/g, '\\"')}"`, { stdio: "pipe" });
    console.log(`\n✅  Saved: ${OUTPUT_FILE}`);
    console.log(`   ${images.length + 1} slides  (1 title + ${images.length} frames)`);
    console.log(`   Auto-advance: ${SECONDS_PER_SLIDE}s per frame`);
    console.log(`\n   To change speed, edit SECONDS_PER_SLIDE at the top of create_slideshow.js`);
    console.log(`   Then re-run:  NODE_PATH=$(npm root -g) node create_slideshow.js`);
  } catch (e) {
    console.warn("Note: Could not patch transition timing automatically. Open PowerPoint → Transitions → set timing manually.");
    console.log(`\n✅  Saved (without auto-timing): ${OUTPUT_FILE}`);
  }
}).catch(err => {
  console.error("Error:", err);
  process.exit(1);
});
