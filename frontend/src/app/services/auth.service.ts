import { Injectable, signal } from '@angular/core';
import { HttpClient, HttpParams, HttpErrorResponse } from '@angular/common/http';
import { Router } from '@angular/router';
import { tap } from 'rxjs/operators';
import { User } from '../models';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly TOKEN_KEY = 'agentiq_token';
  private readonly USER_KEY = 'agentiq_user';
  currentUser = signal<User | null>(this.getSavedUser());

  constructor(private http: HttpClient, private router: Router) {
    if (this.getToken()) {
      this.http.get<User>('/api/auth/me').subscribe({
        next: user => {
          localStorage.setItem(this.USER_KEY, JSON.stringify(user));
          this.currentUser.set(user);
        },
        error: (err: HttpErrorResponse) => {
          if (err.status === 401) this.logout();
        }
      });
    }
  }

  private getSavedUser(): User | null {
    try {
      const saved = localStorage.getItem('agentiq_user');
      return saved ? (JSON.parse(saved) as User) : null;
    } catch {
      return null;
    }
  }

  login(email: string, password: string) {
    // OAuth2 password flow requires the form field to be named "username"; we send the email there.
    const body = new HttpParams().set('username', email).set('password', password);
    return this.http.post<{ access_token: string; token_type: string; user: User }>(
      '/api/auth/token', body,
      { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } }
    ).pipe(tap(res => {
      localStorage.setItem(this.TOKEN_KEY, res.access_token);
      localStorage.setItem(this.USER_KEY, JSON.stringify(res.user));
      this.currentUser.set(res.user);
    }));
  }

  logout() {
    localStorage.removeItem(this.TOKEN_KEY);
    localStorage.removeItem(this.USER_KEY);
    this.currentUser.set(null);
    this.router.navigate(['/login']);
  }

  getToken(): string | null {
    return localStorage.getItem(this.TOKEN_KEY);
  }

  isLoggedIn(): boolean {
    return !!this.getToken();
  }
}
