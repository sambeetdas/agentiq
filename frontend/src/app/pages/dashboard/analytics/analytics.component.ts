import {
  Component, OnInit, OnDestroy, AfterViewChecked,
  ElementRef, ViewChild, signal, ChangeDetectorRef
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { Chart, registerables } from 'chart.js';
import { QueryService } from '../../../services/query.service';
import { SettingsService } from '../../../services/settings.service';
import { AnalyticsResponse } from '../../../models';

Chart.register(...registerables);

@Component({
  selector: 'app-analytics',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './analytics.component.html',
  styleUrl: './analytics.component.scss',
})
export class AnalyticsComponent implements OnInit, AfterViewChecked, OnDestroy {
  @ViewChild('queryTrendCanvas')   queryTrendRef!:    ElementRef<HTMLCanvasElement>;
  @ViewChild('timeTrendCanvas')    timeTrendRef!:     ElementRef<HTMLCanvasElement>;
  @ViewChild('statusCanvas')       statusRef!:        ElementRef<HTMLCanvasElement>;
  @ViewChild('toolsCanvas')        toolsRef!:         ElementRef<HTMLCanvasElement>;
  @ViewChild('mcpCanvas')          mcpRef!:           ElementRef<HTMLCanvasElement>;
  @ViewChild('agentTokensCanvas')  agentTokensRef!:   ElementRef<HTMLCanvasElement>;
  @ViewChild('featureTokensCanvas') featureTokensRef!: ElementRef<HTMLCanvasElement>;

  data = signal<AnalyticsResponse | null>(null);
  loading = signal(true);
  error = signal('');

  private charts: Chart[] = [];
  private chartsBuilt = false;

  constructor(
    private queryService: QueryService,
    private cdr: ChangeDetectorRef,
    public settings: SettingsService,
  ) {}

  ngOnInit() {
    this.queryService.getAnalytics().subscribe({
      next: (d) => {
        this.data.set(d);
        this.loading.set(false);
        this.chartsBuilt = false;
      },
      error: () => { this.error.set('Failed to load analytics.'); this.loading.set(false); },
    });
  }

  ngAfterViewChecked() {
    const d = this.data();
    if (!this.chartsBuilt && d && this.queryTrendRef?.nativeElement) {
      this.chartsBuilt = true;
      this.buildCharts(d);
    }
  }

  ngOnDestroy() { this.destroyCharts(); }

  private destroyCharts() {
    this.charts.forEach(c => c.destroy());
    this.charts = [];
  }

  private buildCharts(d: AnalyticsResponse) {
    this.destroyCharts();

    // ── Query trend ───────────────────────────────────────────────────────
    this.charts.push(new Chart(this.queryTrendRef.nativeElement, {
      type: 'line',
      data: {
        labels: d.queries_per_day.map(b => b.date),
        datasets: [{
          label: 'Queries',
          data: d.queries_per_day.map(b => b.count),
          borderColor: '#1B4F8A',
          backgroundColor: 'rgba(27,79,138,0.10)',
          borderWidth: 2,
          pointRadius: 4,
          pointBackgroundColor: '#1B4F8A',
          fill: true,
          tension: 0.35,
        }],
      },
      options: lineOptions(''),
    }));

    // ── Avg processing time ───────────────────────────────────────────────
    this.charts.push(new Chart(this.timeTrendRef.nativeElement, {
      type: 'line',
      data: {
        labels: d.avg_time_per_day.map(b => b.date),
        datasets: [{
          label: 'Avg ms',
          data: d.avg_time_per_day.map(b => b.avg_ms),
          borderColor: '#7C3AED',
          backgroundColor: 'rgba(124,58,237,0.10)',
          borderWidth: 2,
          pointRadius: 4,
          pointBackgroundColor: '#7C3AED',
          fill: true,
          tension: 0.35,
        }],
      },
      options: lineOptions(' ms'),
    }));

    // ── Status doughnut ───────────────────────────────────────────────────
    this.charts.push(new Chart(this.statusRef.nativeElement, {
      type: 'doughnut',
      data: {
        labels: ['Success', 'Error'],
        datasets: [{
          data: [d.success, d.error],
          backgroundColor: ['#16A34A', '#EA580C'],
          borderWidth: 0,
          hoverOffset: 6,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '68%',
        plugins: {
          legend: { position: 'bottom', labels: { font: { size: 12 }, padding: 16 } },
          tooltip: {
            callbacks: {
              label: ctx => {
                const pct = d.total > 0 ? Math.round((ctx.parsed as number) / d.total * 100) : 0;
                return ` ${ctx.label}: ${ctx.parsed} (${pct}%)`;
              },
            },
          },
        },
      },
    }));

    // ── Top tools horizontal bar ──────────────────────────────────────────
    if (d.top_tools.length > 0) {
      this.charts.push(new Chart(this.toolsRef.nativeElement, {
        type: 'bar',
        data: {
          labels: d.top_tools.map(t => t.tool),
          datasets: [{
            label: 'Calls',
            data: d.top_tools.map(t => t.count),
            backgroundColor: [
              '#1B4F8A','#2563EB','#3B82F6','#60A5FA',
              '#93C5FD','#1e3a5f','#7C3AED','#A78BFA',
            ],
            borderRadius: 4,
            borderSkipped: false,
          }],
        },
        options: {
          indexAxis: 'y' as const,
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { grid: { color: '#f3f4f6' }, ticks: { font: { size: 11 } }, beginAtZero: true },
            y: { grid: { display: false }, ticks: { font: { size: 11 } } },
          },
        },
      }));
    }

    // ── Token consumption by agent (horizontal stacked bar) ──────────────
    if (d.tokens_by_agent.length > 0 && this.agentTokensRef?.nativeElement) {
      this.charts.push(new Chart(this.agentTokensRef.nativeElement, {
        type: 'bar',
        data: {
          labels: d.tokens_by_agent.map(a => a.agent_name.replace(/_/g, ' ')),
          datasets: [
            {
              label: 'Prompt tokens',
              data: d.tokens_by_agent.map(a => a.prompt_tokens),
              backgroundColor: '#6D28D9',
              borderRadius: 3,
            },
            {
              label: 'Response tokens',
              data: d.tokens_by_agent.map(a => a.candidates_tokens),
              backgroundColor: '#065F46',
              borderRadius: 3,
            },
          ],
        },
        options: {
          indexAxis: 'y' as const,
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: 'bottom', labels: { font: { size: 11 } } },
          },
          scales: {
            x: { stacked: true, grid: { color: '#f3f4f6' }, ticks: { font: { size: 10 } }, beginAtZero: true },
            y: { stacked: true, grid: { display: false }, ticks: { font: { size: 11 } } },
          },
        },
      }));
    }

    // ── Token consumption by feature (vertical bar) ───────────────────────
    if (d.tokens_by_feature.length > 0 && this.featureTokensRef?.nativeElement) {
      this.charts.push(new Chart(this.featureTokensRef.nativeElement, {
        type: 'bar',
        data: {
          labels: d.tokens_by_feature.map(f => f.feature_name),
          datasets: [{
            label: 'Total tokens',
            data: d.tokens_by_feature.map(f => f.total_tokens),
            backgroundColor: '#CC2131',
            borderRadius: 4,
            borderSkipped: false,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                afterLabel: (ctx) => {
                  const f = d.tokens_by_feature[ctx.dataIndex];
                  return `  ${f.query_count} quer${f.query_count === 1 ? 'y' : 'ies'}`;
                },
              },
            },
          },
          scales: {
            x: { grid: { display: false }, ticks: { font: { size: 11 } } },
            y: { grid: { color: '#f3f4f6' }, ticks: { font: { size: 10 } }, beginAtZero: true },
          },
        },
      }));
    }

    // ── MCP servers bar ───────────────────────────────────────────────────
    if (d.mcp_servers.length > 0) {
      this.charts.push(new Chart(this.mcpRef.nativeElement, {
        type: 'bar',
        data: {
          labels: d.mcp_servers.map(s => s.server),
          datasets: [{
            label: 'Tools',
            data: d.mcp_servers.map(s => s.tool_count),
            backgroundColor: '#16A34A',
            borderRadius: 4,
            borderSkipped: false,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { grid: { display: false }, ticks: { font: { size: 11 } } },
            y: {
              grid: { color: '#f3f4f6' },
              ticks: { font: { size: 11 }, stepSize: 1 },
              beginAtZero: true,
            },
          },
        },
      }));
    }
  }

  totalTools(d: AnalyticsResponse): number {
    return d.mcp_servers.reduce((sum, s) => sum + s.tool_count, 0);
  }

  formatMs(ms: number): string {
    if (ms >= 1000) return (ms / 1000).toFixed(1) + 's';
    return ms + 'ms';
  }

  formatTokens(n: number): string {
    if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
    if (n >= 1_000)     return (n / 1_000).toFixed(1) + 'K';
    return n.toString();
  }

  estimatedTotalCost(d: AnalyticsResponse): string {
    const val = this.settings.estimateCost(null, null, d.total_tokens);
    return this.settings.formatCost(val);
  }

  get showCost(): boolean {
    return this.settings.settings().showTokenCost;
  }
}

function lineOptions(suffix: string): object {
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: { callbacks: { label: (ctx: any) => ` ${ctx.parsed.y}${suffix}` } },
    },
    scales: {
      x: { grid: { display: false }, ticks: { font: { size: 11 } } },
      y: { grid: { color: '#f3f4f6' }, ticks: { font: { size: 11 } }, beginAtZero: true },
    },
  };
}
