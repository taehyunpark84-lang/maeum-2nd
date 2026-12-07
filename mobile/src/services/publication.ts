type Draft = {
  title: string;
  caption: string;
  anonymous: boolean;
  includePoem?: boolean;
  /** 공유 화면에서 사용자가 확인·수정한 시. 피드에만 쓰이고 갤러리 원본 시는 그대로예요. */
  poem?: string;
};

// Deliberate allowlist: no conversation, interpretation or model scores.
// 시는 사용자가 '시도 함께 공유하기'를 골랐을 때만, 화면에서 확인한 글 그대로 보냅니다.
export function publicationInput(artwork: { id: string }, draft: Draft) {
  const title = draft.title.trim();
  if (!title) throw new Error("제목을 입력해 주세요.");
  const includePoem = draft.includePoem === true;
  return {
    diary_id: artwork.id,
    title,
    caption: draft.caption.trim(),
    anonymous: draft.anonymous,
    include_poem: includePoem,
    poem: includePoem ? (draft.poem ?? "").trim() : "",
  };
}
