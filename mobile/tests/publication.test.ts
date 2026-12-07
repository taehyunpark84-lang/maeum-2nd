import assert from "node:assert/strict";
import test from "node:test";
import { publicationInput } from "../src/services/publication";

test("publication uses only approved public fields even if artwork/draft contain private data", () => {
  const artwork = {
    id: "private-art",
    poem: "private poem",
    messages: ["private conversation"],
    interpretation: "private",
    emotion: 0.9,
  };
  const draft = {
    title: "  공개 제목 ",
    caption: " 선택 설명 ",
    anonymous: true,
    messages: artwork.messages,
  };
  const value = publicationInput(artwork, draft);
  assert.deepEqual(value, {
    diary_id: "private-art",
    title: "공개 제목",
    caption: "선택 설명",
    anonymous: true,
    include_poem: false,
    poem: "",
  });
  assert.ok(!JSON.stringify(value).includes("private conversation"));
  assert.equal(artwork.poem, "private poem");
});

test("blank title cannot be submitted and opting into nickname remains explicit", () => {
  assert.throws(() =>
    publicationInput(
      { id: "a" },
      { title: "  ", caption: "", anonymous: true },
    ),
  );
  assert.equal(
    publicationInput(
      { id: "a" },
      { title: "제목", caption: "", anonymous: false },
    ).anonymous,
    false,
  );
});

test("poem text is sent only when the user opts in, as the text they reviewed", () => {
  const artwork = { id: "a", poem: "private poem" } as { id: string };
  const off = publicationInput(artwork, {
    title: "제목",
    caption: "",
    anonymous: true,
    includePoem: false,
    poem: "edited poem",
  });
  assert.equal(off.include_poem, false);
  assert.equal(off.poem, "");
  assert.ok(!JSON.stringify(off).includes("private poem"));
  const on = publicationInput(artwork, {
    title: "제목",
    caption: "",
    anonymous: true,
    includePoem: true,
    poem: "  고쳐 쓴 시  ",
  });
  assert.equal(on.include_poem, true);
  assert.equal(on.poem, "고쳐 쓴 시");
});
