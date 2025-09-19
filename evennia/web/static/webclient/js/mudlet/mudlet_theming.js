/**
 * Mudlet Theming System
 * Handles theme switching, custom theme creation, and theme persistence
 */

class MudletTheming {
    constructor() {
        this.themes = {
            dark: {
                'mudlet-bg-primary': '#1e1e1e',
                'mudlet-bg-secondary': '#2d2d2d',
                'mudlet-bg-tertiary': '#3a3a3a',
                'mudlet-bg-accent': '#4a4a4a',
                'mudlet-text-primary': '#ffffff',
                'mudlet-text-secondary': '#cccccc',
                'mudlet-text-muted': '#888888',
                'mudlet-accent': '#4a90e2',
                'mudlet-accent-hover': '#5ba3f5',
                'mudlet-border': '#444444',
                'mudlet-border-light': '#555555',
                'mudlet-success': '#44ff44',
                'mudlet-warning': '#ffaa44',
                'mudlet-error': '#ff4444',
                'mudlet-health': '#ff4444',
                'mudlet-mana': '#4444ff',
                'mudlet-move': '#44ff44',
                'mudlet-shadow': 'rgba(0, 0, 0, 0.3)'
            },
            light: {
                'mudlet-bg-primary': '#f8f9fa',
                'mudlet-bg-secondary': '#e9ecef',
                'mudlet-bg-tertiary': '#dee2e6',
                'mudlet-bg-accent': '#ced4da',
                'mudlet-text-primary': '#212529',
                'mudlet-text-secondary': '#495057',
                'mudlet-text-muted': '#6c757d',
                'mudlet-accent': '#007bff',
                'mudlet-accent-hover': '#0056b3',
                'mudlet-border': '#dee2e6',
                'mudlet-border-light': '#e9ecef',
                'mudlet-success': '#28a745',
                'mudlet-warning': '#ffc107',
                'mudlet-error': '#dc3545',
                'mudlet-health': '#dc3545',
                'mudlet-mana': '#007bff',
                'mudlet-move': '#28a745',
                'mudlet-shadow': 'rgba(0, 0, 0, 0.1)'
            },
            'high-contrast': {
                'mudlet-bg-primary': '#000000',
                'mudlet-bg-secondary': '#1a1a1a',
                'mudlet-bg-tertiary': '#333333',
                'mudlet-bg-accent': '#4d4d4d',
                'mudlet-text-primary': '#ffffff',
                'mudlet-text-secondary': '#ffffff',
                'mudlet-text-muted': '#cccccc',
                'mudlet-accent': '#ffff00',
                'mudlet-accent-hover': '#ffff88',
                'mudlet-border': '#ffffff',
                'mudlet-border-light': '#cccccc',
                'mudlet-success': '#00ff00',
                'mudlet-warning': '#ffff00',
                'mudlet-error': '#ff0000',
                'mudlet-health': '#ff0000',
                'mudlet-mana': '#0000ff',
                'mudlet-move': '#00ff00',
                'mudlet-shadow': 'rgba(255, 255, 255, 0.2)'
            }
        };

        this.currentTheme = 'dark';
        this.customTheme = null;
        this.init();
    }

    init() {
        this.loadSavedTheme();
        this.setupEventListeners();
        this.applyTheme(this.currentTheme);
    }

    setupEventListeners() {
        // Theme selection buttons
        document.querySelectorAll('.mudlet-theme-option').forEach(button => {
            button.addEventListener('click', (e) => {
                const theme = e.target.getAttribute('data-theme');
                this.setTheme(theme);
            });
        });

        // Custom theme controls
        const applyCustomBtn = document.getElementById('mudlet-apply-custom-theme');
        if (applyCustomBtn) {
            applyCustomBtn.addEventListener('click', () => this.applyCustomTheme());
        }

        // Modal close buttons
        document.querySelectorAll('.mudlet-modal-close').forEach(button => {
            button.addEventListener('click', () => this.closeModals());
        });

        // Click outside modal to close
        document.querySelectorAll('.mudlet-modal').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) {
                    this.closeModals();
                }
            });
        });
    }

    setTheme(themeName) {
        if (this.themes[themeName]) {
            this.currentTheme = themeName;
            this.customTheme = null;
            this.applyTheme(themeName);
            this.saveTheme();
            this.updateThemeButtons();
        }
    }

    applyTheme(themeName) {
        const root = document.documentElement;
        root.setAttribute('data-theme', themeName);

        const themeVars = this.themes[themeName];
        if (themeVars) {
            Object.entries(themeVars).forEach(([property, value]) => {
                root.style.setProperty(`--${property}`, value);
            });
        }
    }

    applyCustomTheme() {
        const customVars = {
            'mudlet-bg-primary': document.getElementById('custom-bg-primary').value,
            'mudlet-bg-secondary': document.getElementById('custom-bg-secondary').value,
            'mudlet-text-primary': document.getElementById('custom-text-primary').value,
            'mudlet-accent': document.getElementById('custom-accent').value
        };

        // Calculate derived colors
        customVars['mudlet-bg-tertiary'] = this.lightenColor(customVars['mudlet-bg-secondary'], 20);
        customVars['mudlet-bg-accent'] = this.lightenColor(customVars['mudlet-bg-secondary'], 40);
        customVars['mudlet-text-secondary'] = this.lightenColor(customVars['mudlet-text-primary'], -30);
        customVars['mudlet-text-muted'] = this.lightenColor(customVars['mudlet-text-primary'], -50);
        customVars['mudlet-accent-hover'] = this.lightenColor(customVars['mudlet-accent'], 20);
        customVars['mudlet-border'] = this.lightenColor(customVars['mudlet-bg-primary'], 30);
        customVars['mudlet-border-light'] = this.lightenColor(customVars['mudlet-bg-primary'], 50);

        // Apply custom theme
        const root = document.documentElement;
        root.setAttribute('data-theme', 'custom');
        this.currentTheme = 'custom';
        this.customTheme = customVars;

        Object.entries(customVars).forEach(([property, value]) => {
            root.style.setProperty(`--${property}`, value);
        });

        this.saveTheme();
        this.updateThemeButtons();

        // Show success feedback
        this.showNotification('Custom theme applied successfully!');
    }

    lightenColor(color, percent) {
        // Convert hex to RGB
        const hex = color.replace('#', '');
        const r = parseInt(hex.substr(0, 2), 16);
        const g = parseInt(hex.substr(2, 2), 16);
        const b = parseInt(hex.substr(4, 2), 16);

        // Lighten/darken
        const lighten = (c) => Math.min(255, Math.max(0, Math.round(c + (c * percent / 100))));

        const newR = lighten(r);
        const newG = lighten(g);
        const newB = lighten(b);

        // Convert back to hex
        return `#${newR.toString(16).padStart(2, '0')}${newG.toString(16).padStart(2, '0')}${newB.toString(16).padStart(2, '0')}`;
    }

    updateThemeButtons() {
        document.querySelectorAll('.mudlet-theme-option').forEach(button => {
            const theme = button.getAttribute('data-theme');
            if (theme === this.currentTheme) {
                button.classList.add('active');
            } else {
                button.classList.remove('active');
            }
        });
    }

    saveTheme() {
        const themeData = {
            currentTheme: this.currentTheme,
            customTheme: this.customTheme
        };
        localStorage.setItem('mudlet_theme', JSON.stringify(themeData));
    }

    loadSavedTheme() {
        const saved = localStorage.getItem('mudlet_theme');
        if (saved) {
            try {
                const themeData = JSON.parse(saved);
                this.currentTheme = themeData.currentTheme || 'dark';
                this.customTheme = themeData.customTheme;

                if (this.currentTheme === 'custom' && this.customTheme) {
                    // Apply custom theme
                    const root = document.documentElement;
                    root.setAttribute('data-theme', 'custom');
                    Object.entries(this.customTheme).forEach(([property, value]) => {
                        root.style.setProperty(`--${property}`, value);
                    });
                } else {
                    this.applyTheme(this.currentTheme);
                }

                this.updateThemeButtons();
            } catch (e) {
                console.warn('Failed to load saved theme:', e);
                this.setTheme('dark');
            }
        }
    }

    exportTheme() {
        const themeData = {
            currentTheme: this.currentTheme,
            customTheme: this.customTheme,
            timestamp: new Date().toISOString()
        };

        const dataStr = JSON.stringify(themeData, null, 2);
        const dataBlob = new Blob([dataStr], {type: 'application/json'});

        const link = document.createElement('a');
        link.href = URL.createObjectURL(dataBlob);
        link.download = `mudlet_theme_${this.currentTheme}_${Date.now()}.json`;
        link.click();
    }

    importTheme(file) {
        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                const themeData = JSON.parse(e.target.result);
                if (themeData.currentTheme && themeData.customTheme) {
                    this.currentTheme = 'custom';
                    this.customTheme = themeData.customTheme;
                    this.applyCustomTheme();
                    this.showNotification('Theme imported successfully!');
                } else if (themeData.currentTheme) {
                    this.setTheme(themeData.currentTheme);
                    this.showNotification('Theme imported successfully!');
                }
            } catch (e) {
                this.showNotification('Failed to import theme: Invalid file format', 'error');
            }
        };
        reader.readAsText(file);
    }

    closeModals() {
        document.querySelectorAll('.mudlet-modal').forEach(modal => {
            modal.style.display = 'none';
        });
    }

    showNotification(message, type = 'success') {
        // Simple notification - could be enhanced with a proper notification system
        console.log(`Mudlet Theme: ${message}`);

        // For now, just alert. In a real implementation, you'd want a proper notification UI
        if (type === 'error') {
            alert(`Error: ${message}`);
        } else {
            // Could show a toast notification here
            const notification = document.createElement('div');
            notification.textContent = message;
            notification.style.cssText = `
                position: fixed;
                top: 20px;
                right: 20px;
                background: var(--mudlet-success);
                color: white;
                padding: 10px 20px;
                border-radius: 4px;
                z-index: 1001;
                opacity: 0;
                transition: opacity 0.3s ease;
            `;

            document.body.appendChild(notification);

            // Fade in
            setTimeout(() => notification.style.opacity = '1', 10);

            // Fade out and remove
            setTimeout(() => {
                notification.style.opacity = '0';
                setTimeout(() => document.body.removeChild(notification), 300);
            }, 3000);
        }
    }

    // Public API for external scripts
    getCurrentTheme() {
        return this.currentTheme;
    }

    getCustomTheme() {
        return this.customTheme;
    }

    getThemeVariables() {
        if (this.currentTheme === 'custom' && this.customTheme) {
            return this.customTheme;
        }
        return this.themes[this.currentTheme] || this.themes.dark;
    }
}

// Initialize theming system when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.mudletTheming = new MudletTheming();
});

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = MudletTheming;
}