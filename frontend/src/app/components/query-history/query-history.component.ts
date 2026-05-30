import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { QueryRecord } from '../../models';
import { SettingsService } from '../../services/settings.service';
import { MarkdownPipe } from '../../pipes/markdown.pipe';

@Component({
  selector: 'app-query-history',
  standalone: true,
  imports: [CommonModule, MarkdownPipe],
  templateUrl: './query-history.component.html',
  styleUrl: './query-history.component.scss'
})
export class QueryHistoryComponent {
  @Input() records: QueryRecord[] = [];
  @Input() loading = false;
  @Input() currentPage = 1;
  @Input() totalPages = 1;
  @Output() pageChange = new EventEmitter<number>();
  @Output() delete = new EventEmitter<number>();
  @Output() rerun = new EventEmitter<string>();

  constructor(public settings: SettingsService) {}

  estimateCost(r: QueryRecord): string {
    const val = this.settings.estimateCost(r.prompt_tokens, r.candidates_tokens, r.total_tokens);
    return this.settings.formatCost(val);
  }

  get showCost(): boolean {
    return this.settings.settings().showTokenCost;
  }

  expandedId: number | null = null;
  confirmingDeleteId: number | null = null;

  requestDelete(id: number) { this.confirmingDeleteId = id; }
  cancelDelete()            { this.confirmingDeleteId = null; }
  confirmDelete(id: number) { this.confirmingDeleteId = null; this.delete.emit(id); }

  get pages(): number[] {
    return Array.from({ length: this.totalPages }, (_, i) => i + 1);
  }

  toggleExpand(id: number) {
    this.expandedId = this.expandedId === id ? null : id;
  }

  parsedTools(record: QueryRecord): { tool_name: string; status: string; duration_ms: number }[] {
    try { return record.tools_executed ? JSON.parse(record.tools_executed) : []; }
    catch { return []; }
  }

  truncate(text: string, max = 80): string {
    return text.length > max ? text.slice(0, max) + '…' : text;
  }

  formatDate(dt: string): string {
    return new Date(dt).toLocaleString('en-GB', {
      day: '2-digit', month: '2-digit', year: 'numeric',
      hour: '2-digit', minute: '2-digit', second: '2-digit'
    });
  }

  goToPage(p: number) {
    if (p >= 1 && p <= this.totalPages) this.pageChange.emit(p);
  }
}
