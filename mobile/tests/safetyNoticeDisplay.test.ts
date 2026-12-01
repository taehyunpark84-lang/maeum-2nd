import assert from "node:assert/strict";
import test from "node:test";
import { safetyNoticeParts } from "../src/services/safetyNoticeDisplay";

const display = (text: string, streaming = false) =>
  safetyNoticeParts(text, streaming)
    .map((part) => part.text)
    .join("");

test("notice numbers omit markdown and phone URLs while keeping the guidance", () => {
  const raw =
    "한국에서는 **119**로 바로 연락해. 상담전화 [109](tel:+82109?oai_link_source=model_response_hotline)에도 연락할 수 있어.";
  assert.equal(
    display(raw),
    "한국에서는 119로 바로 연락해. 상담전화 109에도 연락할 수 있어.",
  );
  assert.deepEqual(safetyNoticeParts("**119**와 **109**"), [
    { text: "119와 ", bold: false },
    { text: "109", bold: true },
  ]);
  assert.equal(display("[109] 또는 **[109](tel:109)**"), "109 또는 109");
});

test("ordinary brackets, emphasis, URLs, and longer numeric identifiers are unchanged", () => {
  const text =
    "[친구]와 **작품**을 이야기해. https://example.com/x 1109 1090 ID109A";
  assert.equal(display(text), text);
  assert.ok(safetyNoticeParts(text).every((part) => !part.bold));
});

test("every streamed phone-link prefix hides unfinished addresses and preserves following text", () => {
  const raw =
    "상담전화 [109](tel:+82109?oai_link_source=model_response_hotline)에 연락할 수 있어.";
  for (let i = 0; i <= raw.length; i++) {
    const visible = display(raw.slice(0, i), true);
    assert.ok(
      !visible.includes("tel:") && !visible.includes("oai_link_source"),
      visible,
    );
  }
  assert.equal(display(raw, true), "상담전화 109에 연락할 수 있어.");
});

test("bare legacy phone metadata is hidden without creating a callable link", () => {
  assert.equal(
    display("109 (tel:+82109?oai_link_source=model_response_hotline) 안내"),
    "109  안내",
  );
  assert.equal(
    display(
      "[109](https://www.129.go.kr/109?oai_link_source=model_response_hotline)",
    ),
    "109",
  );
});

test("partial ordinary text is never permanently removed", () => {
  for (const text of [
    "괄호 [친구]",
    "코드 a * 1",
    "109(안내)",
    "별표 **중요**",
    "미완성 [109(",
  ]) {
    assert.equal(display(text), text);
  }
});
