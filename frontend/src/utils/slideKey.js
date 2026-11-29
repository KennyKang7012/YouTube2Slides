/**
 * SlideViewer 的 remount key。
 *
 * 切換歷史結果時如果沿用同一個 component instance，`currentSlide` 會停在
 * 上一支影片的位置（例如從 503 張切到 6 張會越界、畫面空白）。用 key 讓
 * React 重新掛載，順便重置縮圖捲動等區域狀態。
 */
export const slideViewerKey = (result) => {
  if (!result) return 'empty';

  const signature = result?.cache?.signature;
  const identity = signature
    ? JSON.stringify(signature)
    : `${result.processing_time ?? ''}|${result.total_frames ?? ''}`;

  return `${result.video_id ?? 'unknown'}|${identity}`;
};
