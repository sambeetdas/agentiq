import { Component, Output, EventEmitter, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { InvokeResponse } from '../../models';
import { MarkdownPipe } from '../../pipes/markdown.pipe';

@Component({
  selector: 'app-query-box',
  standalone: true,
  imports: [CommonModule, FormsModule, MarkdownPipe],
  templateUrl: './query-box.component.html',
  styleUrl: './query-box.component.scss'
})
export class QueryBoxComponent {
  @Input() loading = false;
  @Input() result: InvokeResponse | null = null;
  @Input() error = '';
  @Output() querySubmit = new EventEmitter<string>();

  queryText = '';

  get parsedTools() {
    return this.result?.tools_executed ?? [];
  }

  agentLabel(name: string): string {
    return name ? name.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()) : 'Agent';
  }

  agentClass(_name: string): string {
    return 'agent-primary';
  }

  onSubmit() {
    const q = this.queryText.trim();
    if (q) this.querySubmit.emit(q);
  }

  onKeyDown(event: KeyboardEvent) {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      this.onSubmit();
    }
  }

  clear() {
    this.queryText = '';
  }
}
