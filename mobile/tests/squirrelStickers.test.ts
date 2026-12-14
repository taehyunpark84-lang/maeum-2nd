import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import {
  isSquirrelStickerId,
  squirrelStickerLabel,
  squirrelStickers,
} from "../src/config/squirrelStickers";

test("squirrel sticker catalog has all 22 unique sheet emoticons with bundled PNGs", () => {
  assert.equal(squirrelStickers.length, 22);
  const ids = squirrelStickers.map((item) => item.id);
  assert.equal(new Set(ids).size, 22);
  assert.ok(ids.includes("boil"));
  assert.ok(ids.includes("heart"));

  const stickerSource = fs.readFileSync(
    path.join(process.cwd(), "src/features/online/SquirrelSticker.tsx"),
    "utf8",
  );

  for (const item of squirrelStickers) {
    assert.ok(isSquirrelStickerId(item.id));
    assert.ok(item.id.length <= 16);
    assert.ok(squirrelStickerLabel(item.id).length > 0);
    const pngPath = path.join(process.cwd(), `assets/stickers/${item.id}.png`);
    assert.ok(fs.existsSync(pngPath), `Missing sticker image: ${pngPath}`);
    assert.ok(
      stickerSource.includes(`assets/stickers/${item.id}.png`),
      `Missing static require for ${item.id}`,
    );
  }
});

test("non-emoticon text comments are rejected by sticker validation", () => {
  for (const invalid of ["", "   ", "안녕하세요", "😀", "listen ", "unknown"]) {
    assert.equal(isSquirrelStickerId(invalid), false);
  }
});
