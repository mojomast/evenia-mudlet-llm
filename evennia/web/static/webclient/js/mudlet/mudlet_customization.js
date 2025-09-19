/**
 * Mudlet UI Customization System
 * Handles user interface customization persistence and synchronization
 */

class UICustomization {
    constructor() {
        this.settings = {
            theme: {
                current: 'dark',
                custom: null
            },
            layout: {
                sidebarWidth: 250,
                fontSize: 14,
                showStatusBar: true,
                showLeftSidebar: true,
                showRightSidebar: true,
                showToolbar: true
            },
            preferences: {
                soundEnabled: true,
                notificationsEnabled: true,
                autoSaveEnabled: true,
                compactMode: false
            }
        };

        this.storageKey = 'mudlet_ui_customization';
        this.serverSyncEnabled = false;
        this.userId = null;

        this.init();
    }

    init() {
        this.loadCustomization();
        this.setupServerSync();
        this.applyAllSettings();
    }

    // Settings Management
    saveLayout() {
        const layoutData = {
            theme: this.settings.theme,
            layout: this.settings.layout,
            preferences: this.settings.preferences,
            timestamp: new Date().toISOString(),
            version: '1.0'
        };

        // Save to localStorage
        localStorage.setItem(this.storageKey, JSON.stringify(layoutData));

        // Sync to server if enabled
        if (this.serverSyncEnabled && this.userId) {
            this.syncToServer(layoutData);
        }

        this.showNotification('UI customization saved!');
        return true;
    }

    loadLayout() {
        const saved = localStorage.getItem(this.storageKey);
        if (saved) {
            try {
                const customizationData = JSON.parse(saved);
                this.settings = this.mergeSettings(this.settings, customizationData);
                this.applyAllSettings();
                return true;
            } catch (e) {
                console.warn('Failed to load UI customization:', e);
                return false;
            }
        }
        return false;
    }

    resetToDefaults() {
        if (confirm('Are you sure you want to reset all UI customizations to defaults? This cannot be undone.')) {
            // Clear localStorage
            localStorage.removeItem(this.storageKey);

            // Reset to defaults
            this.settings = {
                theme: { current: 'dark', custom: null },
                layout: {
                    sidebarWidth: 250,
                    fontSize: 14,
                    showStatusBar: true,
                    showLeftSidebar: true,
                    showRightSidebar: true,
                    showToolbar: true
                },
                preferences: {
                    soundEnabled: true,
                    notificationsEnabled: true,
                    autoSaveEnabled: true,
                    compactMode: false
                }
            };

            this.applyAllSettings();

            // Sync reset to server
            if (this.serverSyncEnabled && this.userId) {
                this.syncToServer({ reset: true, timestamp: new Date().toISOString() });
            }

            this.showNotification('UI customization reset to defaults!');
            return true;
        }
        return false;
    }

    mergeSettings(defaults, saved) {
        // Deep merge saved settings with defaults
        const result = JSON.parse(JSON.stringify(defaults));

        const merge = (target, source) => {
            for (const key in source) {
                if (source[key] && typeof source[key] === 'object' && !Array.isArray(source[key])) {
                    if (!target[key]) target[key] = {};
                    merge(target[key], source[key]);
                } else {
                    target[key] = source[key];
                }
            }
        };

        if (saved.theme) merge(result.theme, saved.theme);
        if (saved.layout) merge(result.layout, saved.layout);
        if (saved.preferences) merge(result.preferences, saved.preferences);

        return result;
    }

    applyAllSettings() {
        // Apply theme
        if (window.mudletTheming) {
            if (this.settings.theme.current === 'custom' && this.settings.theme.custom) {
                window.mudletTheming.currentTheme = 'custom';
                window.mudletTheming.customTheme = this.settings.theme.custom;
                window.mudletTheming.applyCustomTheme();
            } else {
                window.mudletTheming.setTheme(this.settings.theme.current);
            }
        }

        // Apply layout
        if (window.mudletLayout) {
            window.mudletLayout.currentSettings = {...this.settings.layout};
            window.mudletLayout.applyLayoutSettings();
            window.mudletLayout.updateControls();
        }

        // Apply preferences
        this.applyPreferences();
    }

    applyPreferences() {
        const { preferences } = this.settings;

        // Sound settings
        if (preferences.soundEnabled !== undefined) {
            // Could integrate with a sound manager here
            console.log('Sound enabled:', preferences.soundEnabled);
        }

        // Notification settings
        if (preferences.notificationsEnabled !== undefined) {
            // Could integrate with notification system
            console.log('Notifications enabled:', preferences.notificationsEnabled);
        }

        // Compact mode
        if (preferences.compactMode) {
            document.documentElement.classList.add('compact-mode');
        } else {
            document.documentElement.classList.remove('compact-mode');
        }
    }

    // Import/Export functionality
    exportCustomization() {
        const exportData = {
            ...this.settings,
            exportedAt: new Date().toISOString(),
            version: '1.0',
            mudletVersion: '1.0.0'
        };

        const dataStr = JSON.stringify(exportData, null, 2);
        const dataBlob = new Blob([dataStr], {type: 'application/json'});

        const link = document.createElement('a');
        link.href = URL.createObjectURL(dataBlob);
        link.download = `mudlet_ui_customization_${Date.now()}.json`;
        link.click();

        this.showNotification('UI customization exported!');
    }

    importCustomization(file) {
        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                const importData = JSON.parse(e.target.result);

                // Validate import data
                if (!this.validateImportData(importData)) {
                    throw new Error('Invalid customization file format');
                }

                // Merge imported settings
                this.settings = this.mergeSettings(this.settings, importData);
                this.applyAllSettings();
                this.saveLayout();

                this.showNotification('UI customization imported successfully!');
            } catch (e) {
                this.showNotification(`Failed to import customization: ${e.message}`, 'error');
            }
        };
        reader.readAsText(file);
    }

    validateImportData(data) {
        // Basic validation - could be more thorough
        return data &&
               typeof data === 'object' &&
               (data.theme || data.layout || data.preferences);
    }

    // Server Synchronization
    setupServerSync() {
        // Check if user is logged in and server sync is available
        // This would need to be integrated with Evennia's authentication system

        // For now, we'll assume server sync is available
        this.serverSyncEnabled = true;
        this.userId = this.getCurrentUserId();
    }

    getCurrentUserId() {
        // This would need to be integrated with Evennia's user system
        // For now, return a placeholder
        return 'anonymous_user';
    }

    async syncToServer(data) {
        if (!this.serverSyncEnabled || !this.userId) return;

        try {
            // Send customization data to server
            // This would use Evennia's WebSocket or AJAX API
            const message = {
                type: 'ui_customization_sync',
                user_id: this.userId,
                data: data
            };

            if (window.Evennia && window.Evennia.msg) {
                window.Evennia.msg(message);
            } else {
                // Fallback: store in a way that can be synced later
                console.log('Server sync not available, storing for later sync');
                localStorage.setItem('mudlet_pending_sync', JSON.stringify(data));
            }
        } catch (e) {
            console.warn('Failed to sync customization to server:', e);
        }
    }

    async loadFromServer() {
        if (!this.serverSyncEnabled || !this.userId) return;

        try {
            // Request customization data from server
            const message = {
                type: 'ui_customization_request',
                user_id: this.userId
            };

            if (window.Evennia && window.Evennia.msg) {
                window.Evennia.msg(message);
            }
        } catch (e) {
            console.warn('Failed to load customization from server:', e);
        }
    }

    // Handle server sync response (would be called by WebSocket handler)
    handleServerSync(data) {
        if (data && (data.theme || data.layout || data.preferences)) {
            // Merge server data with local data
            const serverSettings = this.mergeSettings(this.settings, data);

            // Check if server data is newer
            const localTimestamp = new Date(this.settings.timestamp || 0);
            const serverTimestamp = new Date(data.timestamp || 0);

            if (serverTimestamp > localTimestamp) {
                this.settings = serverSettings;
                this.applyAllSettings();
                this.showNotification('UI customization synced from server!');
            } else if (serverTimestamp < localTimestamp) {
                // Local data is newer, sync to server
                this.syncToServer(this.settings);
            }
        }
    }

    // Public API methods
    getSettings() {
        return JSON.parse(JSON.stringify(this.settings));
    }

    updateTheme(themeSettings) {
        this.settings.theme = {...this.settings.theme, ...themeSettings};
        this.saveLayout();
    }

    updateLayout(layoutSettings) {
        this.settings.layout = {...this.settings.layout, ...layoutSettings};
        this.saveLayout();
    }

    updatePreferences(preferences) {
        this.settings.preferences = {...this.settings.preferences, ...preferences};
        this.saveLayout();
    }

    // Theme shortcuts
    setTheme(themeName) {
        this.settings.theme.current = themeName;
        this.settings.theme.custom = null;
        this.saveLayout();
    }

    setCustomTheme(customTheme) {
        this.settings.theme.current = 'custom';
        this.settings.theme.custom = customTheme;
        this.saveLayout();
    }

    // Layout shortcuts
    setSidebarWidth(width) {
        this.settings.layout.sidebarWidth = width;
        this.saveLayout();
    }

    setFontSize(size) {
        this.settings.layout.fontSize = size;
        this.saveLayout();
    }

    toggleElement(element, visible) {
        const elementMap = {
            'status-bar': 'showStatusBar',
            'left-sidebar': 'showLeftSidebar',
            'right-sidebar': 'showRightSidebar',
            'toolbar': 'showToolbar'
        };

        if (elementMap[element]) {
            this.settings.layout[elementMap[element]] = visible;
            this.saveLayout();
        }
    }

    showNotification(message, type = 'success') {
        // Reuse theming notification system
        if (window.mudletTheming && window.mudletTheming.showNotification) {
            window.mudletTheming.showNotification(message, type);
        } else {
            console.log(`Mudlet Customization: ${message}`);
        }
    }
}

// Initialize customization system when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.uiCustomization = new UICustomization();
});

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = UICustomization;
}