/**
 * Mudlet UI Management
 * Handles UI components, theming, and user interactions
 */

class MudletUI {
    constructor() {
        this.theme = 'dark';
        this.layout = {};
        this.components = new Map();
        this.modals = new Map();

        this.initializeUI();
        this.initializeEventHandlers();
        this.loadSavedPreferences();
    }

    initializeUI() {
        this.initializeModals();
        this.initializeThemeSystem();
        this.initializeLayoutSystem();
        this.initializeComponents();
    }

    initializeModals() {
        // Close modal buttons
        document.querySelectorAll('.mudlet-modal-close').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const modal = e.target.closest('.mudlet-modal');
                if (modal) {
                    modal.style.display = 'none';
                }
            });
        });

        // Click outside modal to close
        document.querySelectorAll('.mudlet-modal').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) {
                    modal.style.display = 'none';
                }
            });
        });
    }

    initializeThemeSystem() {
        // Theme selection buttons
        document.querySelectorAll('.mudlet-theme-option').forEach(btn => {
            btn.addEventListener('click', () => {
                const theme = btn.dataset.theme;
                this.setTheme(theme);
            });
        });

        // Custom theme controls
        const applyCustomBtn = document.getElementById('mudlet-apply-custom-theme');
        if (applyCustomBtn) {
            applyCustomBtn.addEventListener('click', () => {
                this.applyCustomTheme();
            });
        }
    }

    initializeLayoutSystem() {
        // Sidebar width slider
        const sidebarSlider = document.getElementById('sidebar-width-slider');
        const sidebarValue = document.getElementById('sidebar-width-value');

        if (sidebarSlider && sidebarValue) {
            sidebarSlider.addEventListener('input', () => {
                const value = sidebarSlider.value;
                sidebarValue.textContent = value + 'px';
                this.updateSidebarWidth(value);
            });
        }

        // Font size slider
        const fontSlider = document.getElementById('font-size-slider');
        const fontValue = document.getElementById('font-size-value');

        if (fontSlider && fontValue) {
            fontSlider.addEventListener('input', () => {
                const value = fontSlider.value;
                fontValue.textContent = value + 'px';
                this.updateFontSize(value);
            });
        }

        // Visibility toggles
        const toggles = [
            'show-status-bar',
            'show-left-sidebar',
            'show-right-sidebar',
            'show-toolbar'
        ];

        toggles.forEach(toggleId => {
            const toggle = document.getElementById(toggleId);
            if (toggle) {
                toggle.addEventListener('change', () => {
                    this.toggleElementVisibility(toggleId.replace('show-', '').replace('-', '_'), toggle.checked);
                });
            }
        });

        // Layout action buttons
        const saveBtn = document.getElementById('mudlet-save-layout');
        const resetBtn = document.getElementById('mudlet-reset-layout');
        const exportBtn = document.getElementById('mudlet-export-layout');
        const importBtn = document.getElementById('mudlet-import-layout-btn');
        const importInput = document.getElementById('mudlet-import-layout');

        if (saveBtn) saveBtn.addEventListener('click', () => this.saveLayout());
        if (resetBtn) resetBtn.addEventListener('click', () => this.resetLayout());
        if (exportBtn) exportBtn.addEventListener('click', () => this.exportLayout());
        if (importBtn) importBtn.addEventListener('click', () => importInput.click());
        if (importInput) importInput.addEventListener('change', (e) => this.importLayout(e));
    }

    initializeComponents() {
        // Initialize any Mudlet-specific components
        this.initializeGauges();
        this.initializeButtons();
    }

    initializeGauges() {
        // Initialize gauge components with data binding
        const gauges = document.querySelectorAll('.mudlet-gauge');
        gauges.forEach(gauge => {
            const gaugeComponent = new MudletGauge(gauge.id, {
                current: parseInt(gauge.querySelector('.mudlet-gauge-fill').dataset.current) || 0,
                max: parseInt(gauge.querySelector('.mudlet-gauge-fill').dataset.max) || 100,
                color: gauge.querySelector('.mudlet-gauge-fill').dataset.color || '#ff0000'
            });

            this.components.set(gauge.id, gaugeComponent);
        });
    }

    initializeButtons() {
        // Initialize button components
        const buttons = document.querySelectorAll('.mudlet-btn-direction, .mudlet-btn-action');
        buttons.forEach(btn => {
            const buttonComponent = new MudletButton(btn.id, {
                text: btn.textContent,
                callback: () => {
                    const direction = btn.dataset.direction;
                    const action = btn.dataset.action;
                    if (direction && window.MudletClient) {
                        window.MudletClient.sendCommand(direction);
                    } else if (action && window.MudletClient) {
                        window.MudletClient.sendCommand(action);
                    }
                }
            });

            this.components.set(btn.id, buttonComponent);
        });
    }

    initializeEventHandlers() {
        // Global keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            this.handleKeyboardShortcuts(e);
        });

        // Window resize handling
        window.addEventListener('resize', () => {
            this.handleWindowResize();
        });
    }

    handleKeyboardShortcuts(e) {
        // Ctrl+Shift+T: Toggle theme
        if (e.ctrlKey && e.shiftKey && e.key === 'T') {
            e.preventDefault();
            this.cycleTheme();
        }

        // Ctrl+Shift+L: Toggle layout modal
        if (e.ctrlKey && e.shiftKey && e.key === 'L') {
            e.preventDefault();
            this.showLayoutModal();
        }

        // Alt+key combinations for direction buttons
        if (e.altKey) {
            const directionMap = {
                'KeyN': 'north',
                'KeyS': 'south',
                'KeyE': 'east',
                'KeyW': 'west',
                'KeyU': 'up',
                'KeyD': 'down'
            };

            const direction = directionMap[e.code];
            if (direction && window.MudletClient) {
                e.preventDefault();
                window.MudletClient.sendCommand(direction);
            }
        }
    }

    handleWindowResize() {
        // Adjust layout for different screen sizes
        this.adjustLayoutForScreenSize();
    }

    setTheme(themeName) {
        this.theme = themeName;
        document.documentElement.setAttribute('data-theme', themeName);

        // Apply theme-specific styles
        this.applyThemeStyles(themeName);

        // Save preference
        this.savePreferences();

        // Hide theme modal
        const modal = document.getElementById('mudlet-theme-modal');
        if (modal) {
            modal.style.display = 'none';
        }

        console.log(`Theme changed to: ${themeName}`);
    }

    applyThemeStyles(themeName) {
        const root = document.documentElement;

        const themes = {
            dark: {
                '--mudlet-bg-primary': '#1e1e1e',
                '--mudlet-bg-secondary': '#2d2d2d',
                '--mudlet-bg-tertiary': '#3d3d3d',
                '--mudlet-text-primary': '#ffffff',
                '--mudlet-text-secondary': '#cccccc',
                '--mudlet-accent': '#4a90e2',
                '--mudlet-border': '#444444',
                '--mudlet-success': '#4caf50',
                '--mudlet-warning': '#ff9800',
                '--mudlet-error': '#f44336'
            },
            light: {
                '--mudlet-bg-primary': '#ffffff',
                '--mudlet-bg-secondary': '#f5f5f5',
                '--mudlet-bg-tertiary': '#eeeeee',
                '--mudlet-text-primary': '#212121',
                '--mudlet-text-secondary': '#757575',
                '--mudlet-accent': '#2196f3',
                '--mudlet-border': '#e0e0e0',
                '--mudlet-success': '#4caf50',
                '--mudlet-warning': '#ff9800',
                '--mudlet-error': '#f44336'
            },
            'high-contrast': {
                '--mudlet-bg-primary': '#000000',
                '--mudlet-bg-secondary': '#ffffff',
                '--mudlet-bg-tertiary': '#ffffff',
                '--mudlet-text-primary': '#ffffff',
                '--mudlet-text-secondary': '#000000',
                '--mudlet-accent': '#ffff00',
                '--mudlet-border': '#ffffff',
                '--mudlet-success': '#00ff00',
                '--mudlet-warning': '#ffff00',
                '--mudlet-error': '#ff0000'
            }
        };

        const themeVars = themes[themeName];
        if (themeVars) {
            Object.entries(themeVars).forEach(([property, value]) => {
                root.style.setProperty(property, value);
            });
        }
    }

    cycleTheme() {
        const themes = ['dark', 'light', 'high-contrast'];
        const currentIndex = themes.indexOf(this.theme);
        const nextIndex = (currentIndex + 1) % themes.length;
        this.setTheme(themes[nextIndex]);
    }

    applyCustomTheme() {
        const inputs = {
            bgPrimary: document.getElementById('custom-bg-primary'),
            bgSecondary: document.getElementById('custom-bg-secondary'),
            textPrimary: document.getElementById('custom-text-primary'),
            accent: document.getElementById('custom-accent')
        };

        // Apply custom theme values
        const root = document.documentElement;
        Object.entries(inputs).forEach(([key, input]) => {
            if (input && input.value) {
                const cssVar = `--mudlet-${key.replace(/([A-Z])/g, '-$1').toLowerCase()}`;
                root.style.setProperty(cssVar, input.value);
            }
        });

        // Save custom theme
        const customTheme = {};
        Object.entries(inputs).forEach(([key, input]) => {
            if (input) {
                customTheme[key] = input.value;
            }
        });

        localStorage.setItem('mudlet_custom_theme', JSON.stringify(customTheme));
        this.savePreferences();

        console.log('Custom theme applied');
    }

    updateSidebarWidth(width) {
        const leftSidebar = document.getElementById('mudlet-left-sidebar');
        const rightSidebar = document.getElementById('mudlet-right-sidebar');

        if (leftSidebar) leftSidebar.style.width = width + 'px';
        if (rightSidebar) rightSidebar.style.width = width + 'px';

        this.adjustMainContentWidth();
    }

    updateFontSize(size) {
        const root = document.documentElement;
        root.style.setProperty('--mudlet-font-size', size + 'px');

        // Update font size for specific elements
        const elements = document.querySelectorAll('.mudlet-main-output, .mudlet-command-input, .mudlet-gauge-text');
        elements.forEach(el => {
            el.style.fontSize = size + 'px';
        });
    }

    toggleElementVisibility(elementId, visible) {
        const elementMap = {
            'status_bar': 'mudlet-status-bar',
            'left_sidebar': 'mudlet-left-sidebar',
            'right_sidebar': 'mudlet-right-sidebar',
            'toolbar': 'mudlet-toolbar'
        };

        const element = document.getElementById(elementMap[elementId]);
        if (element) {
            element.style.display = visible ? 'block' : 'none';
            this.adjustLayout();
        }
    }

    adjustMainContentWidth() {
        const mainContent = document.getElementById('mudlet-center-content');
        if (!mainContent) return;

        // Calculate available width
        const totalWidth = window.innerWidth;
        const leftSidebar = document.getElementById('mudlet-left-sidebar');
        const rightSidebar = document.getElementById('mudlet-right-sidebar');

        let availableWidth = totalWidth;
        if (leftSidebar && leftSidebar.offsetWidth > 0) {
            availableWidth -= leftSidebar.offsetWidth;
        }
        if (rightSidebar && rightSidebar.offsetWidth > 0) {
            availableWidth -= rightSidebar.offsetWidth;
        }

        mainContent.style.width = Math.max(400, availableWidth) + 'px';
    }

    adjustLayout() {
        this.adjustMainContentWidth();
        // Additional layout adjustments can be added here
    }

    adjustLayoutForScreenSize() {
        const width = window.innerWidth;
        const height = window.innerHeight;

        // Mobile adjustments
        if (width < 768) {
            this.enableMobileLayout();
        } else {
            this.disableMobileLayout();
        }

        this.adjustLayout();
    }

    enableMobileLayout() {
        const client = document.getElementById('mudlet-client');
        if (client) {
            client.classList.add('mobile');
        }

        // Hide sidebars on mobile by default
        this.toggleElementVisibility('left_sidebar', false);
        this.toggleElementVisibility('right_sidebar', false);
    }

    disableMobileLayout() {
        const client = document.getElementById('mudlet-client');
        if (client) {
            client.classList.remove('mobile');
        }

        // Show sidebars on desktop
        this.toggleElementVisibility('left_sidebar', true);
        this.toggleElementVisibility('right_sidebar', true);
    }

    saveLayout() {
        const layout = {
            sidebarWidth: document.getElementById('sidebar-width-slider')?.value || 250,
            fontSize: document.getElementById('font-size-slider')?.value || 14,
            visibility: {
                statusBar: document.getElementById('show-status-bar')?.checked ?? true,
                leftSidebar: document.getElementById('show-left-sidebar')?.checked ?? true,
                rightSidebar: document.getElementById('show-right-sidebar')?.checked ?? true,
                toolbar: document.getElementById('show-toolbar')?.checked ?? true
            },
            theme: this.theme
        };

        localStorage.setItem('mudlet_layout', JSON.stringify(layout));
        this.showNotification('Layout saved successfully', 'success');

        // Hide layout modal
        const modal = document.getElementById('mudlet-layout-modal');
        if (modal) {
            modal.style.display = 'none';
        }
    }

    resetLayout() {
        // Reset to defaults
        localStorage.removeItem('mudlet_layout');

        // Apply default values
        this.updateSidebarWidth(250);
        this.updateFontSize(14);
        this.setTheme('dark');
        this.toggleElementVisibility('status_bar', true);
        this.toggleElementVisibility('left_sidebar', true);
        this.toggleElementVisibility('right_sidebar', true);
        this.toggleElementVisibility('toolbar', true);

        // Update form controls
        const sidebarSlider = document.getElementById('sidebar-width-slider');
        const fontSlider = document.getElementById('font-size-slider');
        const toggles = ['show-status-bar', 'show-left-sidebar', 'show-right-sidebar', 'show-toolbar'];

        if (sidebarSlider) sidebarSlider.value = 250;
        if (fontSlider) fontSlider.value = 14;

        toggles.forEach(id => {
            const toggle = document.getElementById(id);
            if (toggle) toggle.checked = true;
        });

        this.showNotification('Layout reset to defaults', 'info');
    }

    exportLayout() {
        const layout = localStorage.getItem('mudlet_layout') || '{}';
        const blob = new Blob([layout], { type: 'application/json' });
        const url = URL.createObjectURL(blob);

        const a = document.createElement('a');
        a.href = url;
        a.download = 'mudlet_layout.json';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        this.showNotification('Layout exported', 'success');
    }

    importLayout(event) {
        const file = event.target.files[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                const layout = JSON.parse(e.target.result);
                localStorage.setItem('mudlet_layout', JSON.stringify(layout));
                this.applyLayout(layout);
                this.showNotification('Layout imported successfully', 'success');
            } catch (error) {
                this.showNotification('Failed to import layout: Invalid file format', 'error');
            }
        };
        reader.readAsText(file);
    }

    applyLayout(layout) {
        if (layout.sidebarWidth) this.updateSidebarWidth(layout.sidebarWidth);
        if (layout.fontSize) this.updateFontSize(layout.fontSize);
        if (layout.theme) this.setTheme(layout.theme);
        if (layout.visibility) {
            this.toggleElementVisibility('status_bar', layout.visibility.statusBar !== false);
            this.toggleElementVisibility('left_sidebar', layout.visibility.leftSidebar !== false);
            this.toggleElementVisibility('right_sidebar', layout.visibility.rightSidebar !== false);
            this.toggleElementVisibility('toolbar', layout.visibility.toolbar !== false);
        }
    }

    showLayoutModal() {
        const modal = document.getElementById('mudlet-layout-modal');
        if (modal) {
            modal.style.display = 'block';
        }
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `mudlet-notification mudlet-notification-${type}`;
        notification.textContent = message;

        // Add to DOM
        document.body.appendChild(notification);

        // Auto-remove after 3 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.parentNode.removeChild(notification);
            }
        }, 3000);
    }

    savePreferences() {
        const preferences = {
            theme: this.theme,
            customTheme: localStorage.getItem('mudlet_custom_theme'),
            layout: localStorage.getItem('mudlet_layout'),
            lastUpdated: Date.now()
        };

        localStorage.setItem('mudlet_preferences', JSON.stringify(preferences));
    }

    loadSavedPreferences() {
        try {
            const saved = localStorage.getItem('mudlet_preferences');
            if (saved) {
                const preferences = JSON.parse(saved);

                if (preferences.theme) {
                    this.setTheme(preferences.theme);
                }

                if (preferences.customTheme) {
                    const customTheme = JSON.parse(preferences.customTheme);
                    // Apply custom theme values
                    const root = document.documentElement;
                    Object.entries(customTheme).forEach(([key, value]) => {
                        const cssVar = `--mudlet-${key.replace(/([A-Z])/g, '-$1').toLowerCase()}`;
                        root.style.setProperty(cssVar, value);
                    });
                }

                if (preferences.layout) {
                    const layout = JSON.parse(preferences.layout);
                    this.applyLayout(layout);
                }
            }
        } catch (e) {
            console.warn('Failed to load saved preferences:', e);
        }
    }
}

// Mudlet Protocol Handler (simplified)
class MudletProtocol {
    constructor(client) {
        this.client = client;
        this.gmcpEnabled = false;
        this.gmcpModules = new Set();
    }

    sendCommand(command) {
        // Process command through Mudlet triggers and aliases first
        const processedCommand = this.processTriggersAndAliases(command);
        if (processedCommand) {
            // Send through Evennia's websocket
            if (window.Evennia && window.Evennia.msg) {
                window.Evennia.msg.send_text(processedCommand);
            }
        }
    }

    processTriggersAndAliases(command) {
        // Simplified trigger and alias processing
        // In a full implementation, this would check against registered triggers and aliases
        return command; // For now, pass through unchanged
    }

    handleGMCPMessage(data) {
        // Handle GMCP messages
        console.log('GMCP message received:', data);
    }
}

// Initialize UI when DOM is ready
let mudletUI;
document.addEventListener('DOMContentLoaded', () => {
    mudletUI = new MudletUI();
    window.MudletUI = mudletUI;
});