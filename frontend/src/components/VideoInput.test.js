import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import VideoInput from './VideoInput';
import { getOllamaModelsUrl } from '../api/api';

const WHISPER_LABEL = '使用 AI 生成字幕（無字幕或字幕品質不佳時適用）';
const OUTLINE_LABEL = 'AI 翻譯 & 生成 AI 影片大綱';

const whisperSection = () => document.querySelector('.ai-config-section');

beforeEach(() => {
  localStorage.clear();
  jest.restoreAllMocks();
});

describe('重置設定（#6）', () => {
  it('清除 Whisper 勾選、provider 與金鑰', async () => {
    const user = userEvent.setup();
    jest.spyOn(window, 'confirm').mockReturnValue(true);
    jest.spyOn(window, 'alert').mockImplementation(() => {});

    render(<VideoInput onSubmit={jest.fn()} />);

    await user.click(screen.getByRole('checkbox', { name: WHISPER_LABEL }));
    const section = whisperSection();
    await user.selectOptions(section.querySelector('select'), 'groq');
    await user.type(section.querySelector('input'), 'gsk_test_key');

    expect(screen.getByRole('checkbox', { name: WHISPER_LABEL })).toBeChecked();
    expect(whisperSection().querySelector('select')).toHaveValue('groq');

    await user.click(screen.getByRole('button', { name: /重置設定/ }));

    expect(window.confirm).toHaveBeenCalled();
    expect(screen.getByRole('checkbox', { name: WHISPER_LABEL })).not.toBeChecked();
    expect(whisperSection()).toBeNull();

    // 重新展開時應回到預設值，而不是舊的 Groq／金鑰
    await user.click(screen.getByRole('checkbox', { name: WHISPER_LABEL }));
    expect(whisperSection().querySelector('select')).toHaveValue('openai');
    expect(whisperSection().querySelector('input')).toHaveValue('');
  });

  it('使用者取消確認時不會重置', async () => {
    const user = userEvent.setup();
    jest.spyOn(window, 'confirm').mockReturnValue(false);
    jest.spyOn(window, 'alert').mockImplementation(() => {});

    render(<VideoInput onSubmit={jest.fn()} />);

    await user.click(screen.getByRole('checkbox', { name: WHISPER_LABEL }));
    await user.click(screen.getByRole('button', { name: /重置設定/ }));

    expect(screen.getByRole('checkbox', { name: WHISPER_LABEL })).toBeChecked();
  });
});

describe('Ollama 模型清單 URL（#7）', () => {
  it('選擇 Ollama 時以 getOllamaModelsUrl() 取得清單', async () => {
    const user = userEvent.setup();
    const fetchMock = jest
      .spyOn(global, 'fetch')
      .mockResolvedValue({ json: async () => ({ models: [{ name: 'qwen3:cloud' }] }) });

    render(<VideoInput onSubmit={jest.fn()} />);

    await user.click(screen.getByRole('checkbox', { name: OUTLINE_LABEL }));
    const providerSelect = whisperSection().querySelector('select');
    await user.selectOptions(providerSelect, 'ollama');

    expect(fetchMock).toHaveBeenCalledWith(getOllamaModelsUrl());
  });
});
