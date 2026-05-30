import { Component, Input, Output, EventEmitter, computed, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AuthService } from '../../services/auth.service';

@Component({
  selector: 'app-sidebar',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './sidebar.component.html',
  styleUrl: './sidebar.component.scss'
})
export class SidebarComponent {
  @Input() activeSection = 'dashboard';
  @Output() navChange = new EventEmitter<string>();

  expanded = signal(false);

  private readonly allNavItems = [
    { icon: 'dashboard',     label: 'Dashboard',       key: 'dashboard',       adminOnly: false },
    { icon: 'auto_awesome',  label: 'AI Features',     key: 'features',        adminOnly: false },
    { icon: 'extension',     label: 'Configurations',  key: 'configurations',  adminOnly: true  },
    { icon: 'group',         label: 'Users',           key: 'users',           adminOnly: true  },
    { icon: 'analytics',     label: 'Token Analyzer',  key: 'token-analyzer',  adminOnly: true  },
  ];

  navItems = computed(() => {
    const isAdmin = this.auth.currentUser()?.role === 'Administrator';
    return this.allNavItems.filter(item => !item.adminOnly || isAdmin);
  });

  bottomItems = [
    { icon: 'settings',     label: 'Settings', key: 'settings' },
    { icon: 'help_outline', label: 'Help',      key: 'help'     },
  ];

  constructor(private auth: AuthService) {}
}
