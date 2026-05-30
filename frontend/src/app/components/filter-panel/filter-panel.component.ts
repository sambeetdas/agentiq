import { Component, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HistoryFilter } from '../../models';

@Component({
  selector: 'app-filter-panel',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './filter-panel.component.html',
  styleUrl: './filter-panel.component.scss'
})
export class FilterPanelComponent {
  @Output() apply = new EventEmitter<HistoryFilter>();
  @Output() cancel = new EventEmitter<void>();

  filter: HistoryFilter = { status: 'All' };
  statusOptions = ['All', 'success', 'error'];

  onApply() { this.apply.emit({ ...this.filter }); }
  onCancel() { this.cancel.emit(); }
}
