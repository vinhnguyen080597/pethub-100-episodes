export const hasAsset = (
  path: string | null | undefined,
  availableAssets: readonly string[],
): boolean => Boolean(path && availableAssets.includes(path));
