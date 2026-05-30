import { Injectable, signal } from '@angular/core';

export type CostAlertMode = 'disabled' | 'absolute' | 'pct_above_avg' | 'top_percentile';

export interface AppSettings {
  inputCostPer1kTokens:  number;   // $ per 1,000 input/prompt tokens
  outputCostPer1kTokens: number;   // $ per 1,000 output/response tokens
  showTokenCost:         boolean;
  historyPageSize:       number;
  dateFormat:            'en-GB' | 'en-US';
  costAlertMode:         CostAlertMode;
  costAlertValue:        number;
}

const STORAGE_KEY = 'agentiq_settings';

const DEFAULTS: AppSettings = {
  inputCostPer1kTokens:  0.002,
  outputCostPer1kTokens: 0.006,
  showTokenCost:         true,
  historyPageSize:       10,
  dateFormat:            'en-GB',
  costAlertMode:         'disabled',
  costAlertValue:        0,
};

@Injectable({ providedIn: 'root' })
export class SettingsService {
  private readonly _settings = signal<AppSettings>(this._load());

  get settings() { return this._settings.asReadonly(); }

  get defaults(): Readonly<AppSettings> { return DEFAULTS; }

  update(patch: Partial<AppSettings>): void {
    const next = { ...this._settings(), ...patch };
    this._settings.set(next);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  }

  reset(): void {
    this._settings.set({ ...DEFAULTS });
    localStorage.removeItem(STORAGE_KEY);
  }

  /**
   * Estimate cost in USD for one query record.
   * Uses separate input/output rates when both token breakdowns are available;
   * falls back to the average rate applied to total_tokens.
   */
  estimateCost(
    promptTokens: number | undefined | null,
    candidatesTokens: number | undefined | null,
    totalTokens: number | undefined | null,
  ): number | null {
    const s = this._settings();
    if (!s.showTokenCost) return null;

    if (promptTokens != null && candidatesTokens != null) {
      return (promptTokens / 1000) * s.inputCostPer1kTokens
           + (candidatesTokens / 1000) * s.outputCostPer1kTokens;
    }
    if (totalTokens != null) {
      const avgRate = (s.inputCostPer1kTokens + s.outputCostPer1kTokens) / 2;
      return (totalTokens / 1000) * avgRate;
    }
    return null;
  }

  formatCost(value: number | null): string {
    if (value === null) return '—';
    if (value < 0.0001) return '< $0.0001';
    return '$' + value.toFixed(4);
  }

  private _load(): AppSettings {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) return { ...DEFAULTS, ...JSON.parse(raw) };
    } catch { /* ignore */ }
    return { ...DEFAULTS };
  }
}
