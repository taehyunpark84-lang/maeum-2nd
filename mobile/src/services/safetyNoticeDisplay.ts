// 화면 전용: 저장 원문, 모델 입력과 안전 대응 내용은 변경하지 않습니다.
export function safetyNoticeParts(source: string, streaming = false) {
  let text = source
    .replace(
      /\[\*{0,2}(119|109)\*{0,2}\]\((?:tel:[^)\r\n]*|https?:\/\/(?:www\.)?129\.go\.kr\/109[^)\r\n]*)\)/gi,
      "$1",
    )
    .replace(/(\*{1,2})(119|109)\1/g, "$2")
    .replace(/\[109\]/g, "109")
    .replace(/\(?tel:\+?82109(?:\?[^\s)\r\n]*)?\)?/gi, "");
  if (streaming) {
    // 링크가 여러 청크로 나뉘어도 미완성 주소를 화면에 노출하지 않습니다.
    text = text.replace(/\[?\*{0,2}(119|109)\*{0,2}\]?\([^\r\n)]*$/, "$1");
    text = text.replace(/\[\*{0,2}(?:1(?:0(?:9)?|1(?:9)?)?)?$/, "");
    text = text.replace(/\*{1,2}(?:1(?:0(?:9)?|1(?:9)?)?)?\*?$/, "");
  }
  return text
    .split(/\b(109)\b/g)
    .filter(Boolean)
    .map((value) => ({
      text: value,
      bold: value === "109",
    }));
}
