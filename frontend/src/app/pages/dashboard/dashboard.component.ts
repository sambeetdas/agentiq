import { Component, signal, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HeaderComponent } from '../../components/header/header.component';
import { SidebarComponent } from '../../components/sidebar/sidebar.component';
import { ConfigurationsComponent } from '../configurations/configurations.component';
import { UsersComponent } from '../users/users.component';
import { AnalyticsComponent } from './analytics/analytics.component';
import { FeaturesComponent } from '../features/features.component';
import { HelpComponent } from '../help/help.component';
import { SettingsComponent } from '../settings/settings.component';
import { TokenAnalyzerComponent } from '../token-analyzer/token-analyzer.component';
import { AuthService } from '../../services/auth.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [
    CommonModule, FormsModule,
    HeaderComponent, SidebarComponent,
    ConfigurationsComponent, UsersComponent, AnalyticsComponent,
    FeaturesComponent, HelpComponent, SettingsComponent, TokenAnalyzerComponent,
  ],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss'
})
export class DashboardComponent implements OnInit {
  activeSection = signal<string>('dashboard');
  private readonly adminSections = new Set(['configurations', 'users', 'token-analyzer']);

  lastRefreshed = new Date();

  get greeting() {
    const h = new Date().getHours();
    return h < 12 ? 'Good Morning' : h < 17 ? 'Good Afternoon' : 'Good Evening';
  }

  get userName() {
    return this.auth.currentUser()?.full_name ?? this.auth.currentUser()?.email ?? 'User';
  }

  constructor(public auth: AuthService) {}

  onNavChange(section: string) {
    const isAdmin = this.auth.currentUser()?.role === 'Administrator';
    if (this.adminSections.has(section) && !isAdmin) return;
    this.activeSection.set(section);
  }

  ngOnInit() {}

  refresh() { this.lastRefreshed = new Date(); }
}
