import type { ReactNode } from "react";
import { Pressable, Text, View } from "react-native";

export function AccountButton({
  title,
  onPress,
  disabled = false,
  secondary = false,
  icon,
}: {
  title: string;
  onPress: () => void;
  disabled?: boolean;
  secondary?: boolean;
  icon?: ReactNode;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      className={
        secondary
          ? "my-2 min-h-12 flex-row items-center justify-center gap-2 rounded-lg border border-forest/30 px-4 py-3 disabled:opacity-60"
          : "my-2 min-h-12 flex-row items-center justify-center gap-2 rounded-lg bg-forest px-4 py-3 disabled:opacity-60"
      }
    >
      {icon && <View>{icon}</View>}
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
