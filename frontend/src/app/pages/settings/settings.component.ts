import { Component, signal, computed, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { SettingsService, AppSettings } from '../../services/settings.service';

@Component({
  selector: 'app-settings',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './settings.component.html',
  styleUrl: './settings.component.scss',
})
export class SettingsComponent implements OnInit {
  saved = signal(false);
  resetConfirm = signal(false);

  // Local draft — edits here, committed on Save
  draft: AppSettings = { ...this.settingsService.defaults };

  // Live cost preview using draft values
  costPreview = computed(() => {
    const p = this.draft;
    const examplePrompt = 1000;
    const exampleOutput = 500;
    const cost = (examplePrompt / 1000) * p.inputCostPer1kTokens
               + (exampleOutput / 1000) * p.outputCostPer1kTokens;
    return '$' + cost.toFixed(4);
  });

  pageSizeOptions = [10, 25, 50];

  constructor(public settingsService: SettingsService) {}

  ngOnInit() {
    this.draft = { ...this.settingsService.settings() };
  }

  save() {
    this.settingsService.update({ ...this.draft });
    this.saved.set(true);
    this.resetConfirm.set(false);
    setTimeout(() => this.saved.set(false), 3000);
  }

  confirmReset() { this.resetConfirm.set(true); }
  cancelReset()  { this.resetConfirm.set(false); }

  doReset() {
    this.settingsService.reset();
    this.draft = { ...this.settingsService.defaults };
    this.resetConfirm.set(false);
    this.saved.set(true);
    setTimeout(() => this.saved.set(false), 3000);
  }

  formatCostLabel(val: number): string {
    return '$' + val.toFixed(4);
  }

  get alertValueLabel(): string {
    switch (this.draft.costAlertMode) {
      case 'absolute':       return 'Cost threshold';
      case 'pct_above_avg':  return 'Threshold %';
      case 'top_percentile': return 'Top percentile';
      default:               return 'Value';
    }
  }

  get alertValueUnit(): string {
    switch (this.draft.costAlertMode) {
      case 'absolute':       return '$ per query';
      case 'pct_above_avg':  return '% of dataset average';
      case 'top_percentile': return '% of most expensive';
      default:               return '';
    }
  }

  get alertValuePlaceholder(): string {
    switch (this.draft.costAlertMode) {
      case 'absolute':       return '0.0500';
      case 'pct_above_avg':  return '150';
      case 'top_percentile': return '10';
      default:               return '';
    }
  }

  get alertValueHint(): string {
    switch (this.draft.costAlertMode) {
      case 'absolute':       return 'Cost cells above this dollar amount will turn red in Token Analyzer.';
      case 'pct_above_avg':  return 'E.g. 150 = alert when cost > 1.5 × the current dataset average.';
      case 'top_percentile': return 'E.g. 10 = the most expensive 10% of queries turn red.';
      default:               return '';
    }
  }
}
