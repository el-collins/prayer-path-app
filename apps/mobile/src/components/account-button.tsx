import { Pressable, Text } from "react-native";

export function AccountButton({
  title,
  onPress,
  disabled = false,
  secondary = false,
}: {
  title: string;
  onPress: () => void;
  disabled?: boolean;
  secondary?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      className={
        secondary
          ? "my-2 min-h-12 items-center justify-center rounded-lg border border-forest/30 px-4 py-3 disabled:opacity-60"
          : "my-2 min-h-12 items-center justify-center rounded-lg bg-forest px-4 py-3 disabled:opacity-60"
      }
    >
      <Text
        className={
          secondary
            ? "text-base font-semibold text-forest"
            : "text-base font-semibold text-white"
        }
      >
        {title}
      </Text>
    </Pressable>
  );
}
