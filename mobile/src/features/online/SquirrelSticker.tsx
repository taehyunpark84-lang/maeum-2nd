import { Image, Pressable, View, type ImageSourcePropType } from "react-native";
import { Copy, colors } from "../../components/ui";
import {
  isSquirrelStickerId,
  squirrelStickerLabel,
  squirrelStickers,
  type SquirrelStickerId,
} from "../../config/squirrelStickers";

export {
  isSquirrelStickerId,
  squirrelStickerLabel,
  squirrelStickers,
  type SquirrelStickerId,
};

const stickerSources: Record<SquirrelStickerId, ImageSourcePropType> = {
  listen: require("../../../assets/stickers/listen.png"),
  agree: require("../../../assets/stickers/agree.png"),
  my_word: require("../../../assets/stickers/my_word.png"),
  typing: require("../../../assets/stickers/typing.png"),
  you_can: require("../../../assets/stickers/you_can.png"),
  okay: require("../../../assets/stickers/okay.png"),
  oh_no: require("../../../assets/stickers/oh_no.png"),
  huh: require("../../../assets/stickers/huh.png"),
  understood: require("../../../assets/stickers/understood.png"),
  too_much: require("../../../assets/stickers/too_much.png"),
  boil: require("../../../assets/stickers/boil.png"),
  not_that: require("../../../assets/stickers/not_that.png"),
  tears: require("../../../assets/stickers/tears.png"),
  upset: require("../../../assets/stickers/upset.png"),
  tired: require("../../../assets/stickers/tired.png"),
  gasp: require("../../../assets/stickers/gasp.png"),
  love: require("../../../assets/stickers/love.png"),
  best: require("../../../assets/stickers/best.png"),
  relieved: require("../../../assets/stickers/relieved.png"),
  heart: require("../../../assets/stickers/heart.png"),
  well_done: require("../../../assets/stickers/well_done.png"),
  nice: require("../../../assets/stickers/nice.png"),
};

/** Renders a cropped squirrel emoticon image from the sticker pack. */
export function SquirrelSticker({
  id,
  size = 76,
}: {
  id: SquirrelStickerId;
  size?: number;
}) {
  return (
    <Image
      source={stickerSources[id]}
      style={{ width: size, height: size }}
      resizeMode="contain"
      accessibilityLabel={`${squirrelStickerLabel(id)} 다람쥐 이모티콘`}
    />
  );
}

/** Renders a posted comment: emoticon image for sticker IDs, plain text for legacy comments. */
export function SquirrelStickerComment({
  value,
  size = 84,
}: {
  value: string;
  size?: number;
}) {
  if (isSquirrelStickerId(value)) {
    return <SquirrelSticker id={value} size={size} />;
  }
  return <Copy>{value}</Copy>;
}

/** Emoticon-only picker for community feed comments (replaces text input). */
export function SquirrelStickerPicker({
  selectedId,
  onSelect,
}: {
  selectedId: string;
  onSelect: (nextId: string) => void;
}) {
  return (
    <View style={{ gap: 10 }}>
      <Copy muted>다람쥐 이모티콘만 댓글로 남길 수 있어요</Copy>
      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
        {squirrelStickers.map((sticker) => {
          const selected = selectedId === sticker.id;
          return (
            <Pressable
              key={sticker.id}
              accessibilityRole="button"
              accessibilityLabel={`${sticker.label} 다람쥐 이모티콘 선택`}
              accessibilityState={{ selected }}
              onPress={() => onSelect(selected ? "" : sticker.id)}
              style={{
                width: 68,
                height: 68,
                borderRadius: 16,
                padding: 4,
                alignItems: "center",
                justifyContent: "center",
                backgroundColor: selected ? "#E4EAD9" : "#F4F0E8",
                borderWidth: selected ? 1.5 : 0,
                borderColor: colors.green,
              }}
            >
              <SquirrelSticker id={sticker.id} size={60} />
            </Pressable>
          );
        })}
      </View>
      {isSquirrelStickerId(selectedId) ? (
        <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
          <Copy>선택한 이모티콘</Copy>
          <SquirrelSticker id={selectedId} size={76} />
          <Copy muted>{squirrelStickerLabel(selectedId)}</Copy>
        </View>
      ) : null}
    </View>
  );
}
