/**
 * Mudlet Layout Management System
 * Handles responsive design, layout customization, and user preferences
 */

class MudletLayout {
    constructor() {
        this.defaultSettings = {
            sidebarWidth: 250,
            fontSize: 14,
            showStatusBar: true,
            showLeftSidebar: true,
            showRightSidebar: true,
            showToolbar: true
        };

        this.currentSettings = {...this.defaultSettings};
        this.touchEnabled = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
        this.init();
    }

    init() {
        this.loadSavedLayout();
        this.setupEventListeners();
        this.applyLayoutSettings();
        this.setupResponsiveBehavior();
        this.setupTouchGestures();

        // Update UI controls to reflect current settings
        this.updateControls();
    }

    setupEventListeners() {
        // Layout modal controls
        const sidebarSlider = document.getElementById('sidebar-width-slider');
        const fontSizeSlider = document.getElementById('font-size-slider');

        if (sidebarSlider) {
            sidebarSlider.addEventListener('input', (e) => {
                this.updateSidebarWidth(e.target.value);
                document.getElementById('sidebar-width-value').textContent = `${e.target.value}px`;
            });
        }

        if (fontSizeSlider) {
            fontSizeSlider.addEventListener('input', (e) => {
                this.updateFontSize(e.target.value);
                document.getElementById('font-size-value').textContent = `${e.target.value}px`;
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
            const checkbox = document.getElementById(toggleId);
            if (checkbox) {
                checkbox.addEventListener('change', (e) => {
                    const elementType = toggleId.replace('show-', '').replace('-', '_');
                    this.toggleElementVisibility(elementType, e.target.checked);
                });
            }
        });

        // Action buttons
        const saveBtn = document.getElementById('mudlet-save-layout');
        const resetBtn = document.getElementById('mudlet-reset-layout');
        const exportBtn = document.getElementById('mudlet-export-layout');
        const importBtn = document.getElementById('mudlet-import-layout-btn');
        const importInput = document.getElementById('mudlet-import-layout');

        if (saveBtn) saveBtn.addEventListener('click', () => this.saveLayout());
        if (resetBtn) resetBtn.addEventListener('click', () => this.resetLayout());
        if (exportBtn) exportBtn.addEventListener('click', () => this.exportLayout());
        if (importBtn) importBtn.addEventListener('click', () => importInput?.click());
        if (importInput) importInput.addEventListener('change', (e) => this.importLayout(e.target.files[0]));

        // Toolbar buttons
        const themeBtn = document.getElementById('mudlet-theme-btn');
        const layoutBtn = document.getElementById('mudlet-layout-btn');

        if (themeBtn) themeBtn.addEventListener('click', () => this.showThemeModal());
        if (layoutBtn) layoutBtn.addEventListener('click', () => this.showLayoutModal());

        // Window resize handling
        window.addEventListener('resize', () => this.handleWindowResize());
    }

    updateSidebarWidth(width) {
        this.currentSettings.sidebarWidth = parseInt(width);
        document.documentElement.style.setProperty('--sidebar-width', `${width}px`);

        const sidebars = document.querySelectorAll('.mudlet-sidebar');
        sidebars.forEach(sidebar => {
            sidebar.style.width = `${width}px`;
        });

        this.saveLayout();
    }

    updateFontSize(size) {
        this.currentSettings.fontSize = parseInt(size);
        document.documentElement.style.setProperty('--font-size', `${size}px`);
        document.getElementById('mudlet-client').style.fontSize = `${size}px`;
        this.saveLayout();
    }

    toggleElementVisibility(elementType, visible) {
        this.currentSettings[elementType] = visible;

        const elementMap = {
            status_bar: '#mudlet-status-bar',
            left_sidebar: '#mudlet-left-sidebar',
            right_sidebar: '#mudlet-right-sidebar',
            toolbar: '#mudlet-toolbar'
        };

        const selector = elementMap[elementType];
        if (selector) {
            const element = document.querySelector(selector);
            if (element) {
                element.style.display = visible ? '' : 'none';
            }
        }

        this.saveLayout();
    }

    applyLayoutSettings() {
        // Apply sidebar width
        document.documentElement.style.setProperty('--sidebar-width', `${this.currentSettings.sidebarWidth}px`);
        const sidebars = document.querySelectorAll('.mudlet-sidebar');
        sidebars.forEach(sidebar => {
            sidebar.style.width = `${this.currentSettings.sidebarWidth}px`;
        });

        // Apply font size
        document.documentElement.style.setProperty('--font-size', `${this.currentSettings.fontSize}px`);
        document.getElementById('mudlet-client').style.fontSize = `${this.currentSettings.fontSize}px`;

        // Apply visibility settings
        this.toggleElementVisibility('status_bar', this.currentSettings.showStatusBar);
        this.toggleElementVisibility('left_sidebar', this.currentSettings.showLeftSidebar);
        this.toggleElementVisibility('right_sidebar', this.currentSettings.showRightSidebar);
        this.toggleElementVisibility('toolbar', this.currentSettings.showToolbar);
    }

    saveLayout() {
        const layoutData = {
            ...this.currentSettings,
            timestamp: new Date().toISOString()
        };
        localStorage.setItem('mudlet_layout', JSON.stringify(layoutData));
        this.showNotification('Layout saved successfully!');
    }

    loadSavedLayout() {
        const saved = localStorage.getItem('mudlet_layout');
        if (saved) {
            try {
                const layoutData = JSON.parse(saved);
                this.currentSettings = {...this.defaultSettings, ...layoutData};
                this.applyLayoutSettings();
            } catch (e) {
                console.warn('Failed to load saved layout:', e);
            }
        }
    }

    resetLayout() {
        if (confirm('Are you sure you want to reset the layout to defaults?')) {
            this.currentSettings = {...this.defaultSettings};
            this.applyLayoutSettings();
            this.updateControls();
            localStorage.removeItem('mudlet_layout');
            this.showNotification('Layout reset to defaults!');
        }
    }

    exportLayout() {
        const layoutData = {
            ...this.currentSettings,
            timestamp: new Date().toISOString(),
            version: '1.0'
        };

        const dataStr = JSON.stringify(layoutData, null, 2);
        const dataBlob = new Blob([dataStr], {type: 'application/json'});

        const link = document.createElement('a');
        link.href = URL.createObjectURL(dataBlob);
        link.download = `mudlet_layout_${Date.now()}.json`;
        link.click();
    }

    importLayout(file) {
        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                const layoutData = JSON.parse(e.target.result);
                this.currentSettings = {...this.defaultSettings, ...layoutData};
                this.applyLayoutSettings();
                this.updateControls();
                this.saveLayout();
                this.showNotification('Layout imported successfully!');
            } catch (e) {
                this.showNotification('Failed to import layout: Invalid file format', 'error');
            }
        };
        reader.readAsText(file);
    }

    updateControls() {
        // Update slider values
        const sidebarSlider = document.getElementById('sidebar-width-slider');
        const fontSizeSlider = document.getElementById('font-size-slider');

        if (sidebarSlider) {
            sidebarSlider.value = this.currentSettings.sidebarWidth;
            document.getElementById('sidebar-width-value').textContent = `${this.currentSettings.sidebarWidth}px`;
        }

        if (fontSizeSlider) {
            fontSizeSlider.value = this.currentSettings.fontSize;
            document.getElementById('font-size-value').textContent = `${this.currentSettings.fontSize}px`;
        }

        // Update checkboxes
        const toggles = [
            {id: 'show-status-bar', setting: 'showStatusBar'},
            {id: 'show-left-sidebar', setting: 'showLeftSidebar'},
            {id: 'show-right-sidebar', setting: 'showRightSidebar'},
            {id: 'show-toolbar', setting: 'showToolbar'}
        ];

        toggles.forEach(({id, setting}) => {
            const checkbox = document.getElementById(id);
            if (checkbox) {
                checkbox.checked = this.currentSettings[setting];
            }
        });
    }

    setupResponsiveBehavior() {
        const checkResponsive = () => {
            const width = window.innerWidth;
            const height = window.innerHeight;

            // Mobile breakpoint
            if (width <= 480) {
                this.enterMobileMode();
            } else if (width <= 768) {
                this.enterTabletMode();
            } else {
                this.exitMobileMode();
            }
        };

        window.addEventListener('resize', checkResponsive);
        checkResponsive(); // Initial check
    }

    enterMobileMode() {
        document.documentElement.classList.add('mobile-mode');
        document.documentElement.classList.remove('tablet-mode');

        // Auto-hide sidebars on very small screens
        if (window.innerWidth <= 480) {
            this.tempHideSidebars();
        }
    }

    enterTabletMode() {
        document.documentElement.classList.add('tablet-mode');
        document.documentElement.classList.remove('mobile-mode');
    }

    exitMobileMode() {
        document.documentElement.classList.remove('mobile-mode', 'tablet-mode');
        this.restoreSidebars();
    }

    tempHideSidebars() {
        // Temporarily hide sidebars for mobile, but remember original state
        this.mobileSidebarState = {
            left: this.currentSettings.showLeftSidebar,
            right: this.currentSettings.showRightSidebar
        };

        this.toggleElementVisibility('left_sidebar', false);
        this.toggleElementVisibility('right_sidebar', false);
    }

    restoreSidebars() {
        if (this.mobileSidebarState) {
            this.toggleElementVisibility('left_sidebar', this.mobileSidebarState.left);
            this.toggleElementVisibility('right_sidebar', this.mobileSidebarState.right);
            this.mobileSidebarState = null;
        }
    }

    setupTouchGestures() {
        if (!this.touchEnabled) return;

        let startX = 0;
        let startY = 0;
        let isSwipe = false;

        const mainContent = document.getElementById('mudlet-center-content');

        if (mainContent) {
            mainContent.addEventListener('touchstart', (e) => {
                startX = e.touches[0].clientX;
                startY = e.touches[0].clientY;
                isSwipe = false;
            });

            mainContent.addEventListener('touchmove', (e) => {
                if (!startX || !startY) return;

                const diffX = e.touches[0].clientX - startX;
                const diffY = e.touches[0].clientY - startY;

                // Detect horizontal swipe
                if (Math.abs(diffX) > Math.abs(diffY) && Math.abs(diffX) > 50) {
                    isSwipe = true;
                    e.preventDefault(); // Prevent scrolling

                    // Show swipe hint for sidebar toggle
                    this.showSwipeHint(diffX > 0 ? 'left' : 'right');
                }
            });

            mainContent.addEventListener('touchend', (e) => {
                if (isSwipe && startX && startY) {
                    const diffX = e.changedTouches[0].clientX - startX;

                    if (Math.abs(diffX) > 100) { // Minimum swipe distance
                        if (diffX > 0) {
                            this.toggleSidebar('left');
                        } else {
                            this.toggleSidebar('right');
                        }
                    }
                }

                this.hideSwipeHint();
                startX = startY = 0;
                isSwipe = false;
            });
        }
    }

    toggleSidebar(side) {
        const setting = side === 'left' ? 'showLeftSidebar' : 'showRightSidebar';
        const currentValue = this.currentSettings[setting];
        this.toggleElementVisibility(setting.replace('show', '').toLowerCase().replace('sidebar', '_sidebar'), !currentValue);
    }

    showSwipeHint(direction) {
        if (this.swipeHint) return;

        this.swipeHint = document.createElement('div');
        this.swipeHint.textContent = direction === 'left' ? '⬅️ Swipe to show sidebar' : '➡️ Swipe to show sidebar';
        this.swipeHint.style.cssText = `
            position: fixed;
            top: 50%;
            ${direction === 'left' ? 'left: 20px;' : 'right: 20px;'}
            background: var(--mudlet-accent);
            color: white;
            padding: 10px 15px;
            border-radius: 5px;
            z-index: 1000;
            pointer-events: none;
            opacity: 0.8;
        `;

        document.body.appendChild(this.swipeHint);
    }

    hideSwipeHint() {
        if (this.swipeHint) {
            document.body.removeChild(this.swipeHint);
            this.swipeHint = null;
        }
    }

    showThemeModal() {
        const modal = document.getElementById('mudlet-theme-modal');
        if (modal) modal.style.display = 'flex';
    }

    showLayoutModal() {
        const modal = document.getElementById('mudlet-layout-modal');
        if (modal) modal.style.display = 'flex';
    }

    handleWindowResize() {
        // Handle virtual keyboard on mobile
        if (this.touchEnabled) {
            const viewportHeight = window.visualViewport?.height || window.innerHeight;
            const windowHeight = window.innerHeight;

            if (viewportHeight < windowHeight * 0.8) {
                // Virtual keyboard is likely open
                document.documentElement.classList.add('virtual-keyboard-active');
            } else {
                document.documentElement.classList.remove('virtual-keyboard-active');
            }
        }
    }

    showNotification(message, type = 'success') {
        // Reuse theming notification system
        if (window.mudletTheming && window.mudletTheming.showNotification) {
            window.mudletTheming.showNotification(message, type);
        } else {
            console.log(`Mudlet Layout: ${message}`);
        }
    }

    // Public API
    getCurrentSettings() {
        return {...this.currentSettings};
    }

    setSetting(key, value) {
        if (key in this.currentSettings) {
            this.currentSettings[key] = value;
            this.applyLayoutSettings();
            this.saveLayout();
        }
    }
}

// Initialize layout system when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.mudletLayout = new MudletLayout();
});

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = MudletLayout;
}