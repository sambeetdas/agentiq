import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { AuthService } from '../../services/auth.service';

@Component({
  selector: 'app-header',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './header.component.html',
  styleUrl: './header.component.scss'
})
export class HeaderComponent {
  @Input() lastRefreshed: Date = new Date();
  @Output() refreshClick = new EventEmitter<void>();
  showUserMenu = false;

  constructor(public auth: AuthService) {}

  get user() { return this.auth.currentUser(); }
  get initials() {
    return (this.user?.full_name ?? 'U').split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);
  }

  logout() { this.auth.logout(); }
}
