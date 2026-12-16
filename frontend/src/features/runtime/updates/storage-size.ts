export function storageSize(bytes: number) {
  const index = Math.min(4, Math.floor(Math.log2(Math.max(1, bytes)) / 10));
  return `${Number((bytes / 1024 ** index).toFixed(1))} ${["B", "KiB", "MiB", "GiB", "TiB"][index]}`;
}
