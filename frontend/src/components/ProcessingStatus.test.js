import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';

import ProcessingStatus from './ProcessingStatus';
import { getJobStatus } from '../api/api';

jest.mock('../api/api', () => ({
  getJobStatus: jest.fn(),
}));

describe('ProcessingStatus', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('顯示完成狀態與訊息', async () => {
    getJobStatus.mockResolvedValue({
      status: 'completed',
      progress: 100,
      message: '處理完成',
      current_step: 'complete',
      history: [],
    });

    render(<ProcessingStatus jobId="job-1" />);

    expect(await screen.findByText('已完成')).toBeInTheDocument();
    expect(screen.getByText('處理完成')).toBeInTheDocument();
    expect(getJobStatus).toHaveBeenCalledWith('job-1');
  });

  it('顯示失敗狀態', async () => {
    getJobStatus.mockResolvedValue({
      status: 'failed',
      progress: 40,
      message: '下載失敗',
      current_step: 'download_video',
      history: [],
    });

    render(<ProcessingStatus jobId="job-2" />);

    expect(await screen.findByText('處理失敗')).toBeInTheDocument();
    expect(screen.getByText('下載失敗')).toBeInTheDocument();
  });

  it('沒有 jobId 時不呼叫 API', async () => {
    render(<ProcessingStatus jobId={null} />);

    await waitFor(() => expect(getJobStatus).not.toHaveBeenCalled());
  });
});
