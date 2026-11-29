import { slideViewerKey } from './slideKey';

const baseResult = (overrides = {}) => ({
  video_id: 'vid1',
  total_frames: 6,
  processing_time: 1.5,
  cache: { signature: { quality: '480', translate_to: null, ai_provider: null } },
  ...overrides,
});

describe('slideViewerKey', () => {
  it('回傳固定值給空結果', () => {
    expect(slideViewerKey(null)).toBe('empty');
    expect(slideViewerKey(undefined)).toBe('empty');
  });

  it('同一份結果的 key 穩定（避免每次 render 都 remount）', () => {
    const result = baseResult();
    expect(slideViewerKey(result)).toBe(slideViewerKey(result));
  });

  it('不同影片會得到不同 key', () => {
    expect(slideViewerKey(baseResult())).not.toBe(
      slideViewerKey(baseResult({ video_id: 'vid2' }))
    );
  });

  it('同影片但翻譯參數不同也要換 key', () => {
    const zh = baseResult({
      cache: { signature: { quality: '480', translate_to: 'zh-TW' } },
    });
    const ja = baseResult({
      cache: { signature: { quality: '480', translate_to: 'ja' } },
    });
    expect(slideViewerKey(zh)).not.toBe(slideViewerKey(ja));
  });

  it('沒有 signature 的舊結果用 processing_time／frames 區分', () => {
    const first = { video_id: 'vid1', total_frames: 6, processing_time: 1.5 };
    const second = { video_id: 'vid1', total_frames: 6, processing_time: 2.5 };
    expect(slideViewerKey(first)).not.toBe(slideViewerKey(second));
  });
});
