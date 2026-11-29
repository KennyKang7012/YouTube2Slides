import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';

import SlideViewer from './SlideViewer';

const makeResult = (frameCount, videoId = 'vid1') => ({
  video_id: videoId,
  title: 'Test video',
  total_frames: frameCount,
  frames: Array.from({ length: frameCount }, (_, index) => ({
    index: index + 1,
    timestamp: index,
    path: `../storage/frames/${videoId}/480/frame_${index}.jpg`,
    filename: `frame_${index}.jpg`,
    subtitle: 'subtitle',
    size_bytes: 1,
  })),
  subtitles: {},
  processing_time: 1,
  cache: { signature: { quality: '480' } },
});

describe('切換結果重置頁碼（#5）', () => {
  it('重新掛載（key 改變）後回到第 1 張', () => {
    const first = render(
      <SlideViewer key="entry-a" result={makeResult(10)} onReset={jest.fn()} />
    );

    fireEvent.keyDown(window, { key: 'ArrowRight' });
    fireEvent.keyDown(window, { key: 'ArrowRight' });
    expect(screen.getByText(/第 3 張，共 10 張/)).toBeInTheDocument();

    first.unmount();

    render(
      <SlideViewer key="entry-b" result={makeResult(3, 'vid2')} onReset={jest.fn()} />
    );
    expect(screen.getByText(/第 1 張，共 3 張/)).toBeInTheDocument();
  });

  it('同一份結果重新渲染不會重置頁碼', () => {
    const result = makeResult(10);
    const { rerender } = render(
      <SlideViewer key="same" result={result} onReset={jest.fn()} />
    );

    fireEvent.keyDown(window, { key: 'ArrowRight' });
    expect(screen.getByText(/第 2 張，共 10 張/)).toBeInTheDocument();

    rerender(<SlideViewer key="same" result={result} onReset={jest.fn()} />);
    expect(screen.getByText(/第 2 張，共 10 張/)).toBeInTheDocument();
  });
});
