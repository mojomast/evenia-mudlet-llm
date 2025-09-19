/**
 * Mudlet-Style Interface Implementation
 * Recreates Mudlet's default layout with main output, command input, status gauges, sidebar, and dockable windows
 */

class MudletInterface {
    constructor(options = {}) {
        this.options = {
            container: document.body,
            theme: 'dark',
            ...options
        };

        this.components = {};
        this.layout = {
            mainOutput: null,
            commandInput: null,
            statusGauges: [],
            sidebar: null,
            dockedWindows: [],
            floatingWindows: []
        };

        this.init();
    }

    init() {
        this.createMainLayout();
        this.createMainOutput();
        this.createCommandInput();
        this.createStatusGauges();
        this.createSidebar();
        this.setupResponsiveLayout();
        this.loadLayout();
    }

    createMainLayout() {
        // Create main container structure
        this.container = document.createElement('div');
        this.container.id = 'mudlet-interface';
        this.container.className = 'mudlet-interface';

        this.container.innerHTML = `
            <div class="mudlet-top-bar">
                <div class="mudlet-title">Evennia - Mudlet Client</div>
                <div class="mudlet-menu">
                    <button id="menu-settings">Settings</button>
                    <button id="menu-script-editor">Script Editor</button>
                    <button id="menu-package-manager">Packages</button>
                </div>
            </div>
            <div class="mudlet-main-area">
                <div class="mudlet-sidebar" id="mudlet-sidebar"></div>
                <div class="mudlet-center-area">
                    <div class="mudlet-status-bar" id="mudlet-status-bar"></div>
                    <div class="mudlet-output-area" id="mudlet-output-area"></div>
                    <div class="mudlet-command-area" id="mudlet-command-area"></div>
                </div>
            </div>
        `;

        this.options.container.appendChild(this.container);

        // Get references
        this.sidebarElement = this.container.querySelector('#mudlet-sidebar');
        this.statusBarElement = this.container.querySelector('#mudlet-status-bar');
        this.outputAreaElement = this.container.querySelector('#mudlet-output-area');
        this.commandAreaElement = this.container.querySelector('#mudlet-command-area');
    }

    createMainOutput() {
        // Create main output window
        this.layout.mainOutput = new MudletWindow('main_output', {
            title: 'Main Output',
            x: 200, // Leave space for sidebar
            y: 50,  // Below top bar
            width: window.innerWidth - 250,
            height: window.innerHeight - 150,
            resizable: true,
            dockable: true,
            minimizable: false,
            closable: false,
            draggable: false // Main window typically not draggable
        });

        // Style as main output
        this.layout.mainOutput.element.classList.add('mudlet-main-output');
        this.layout.mainOutput.contentElement.innerHTML = `
            <div class="mudlet-output-scroll">
                <div class="mudlet-output-content" id="output-content"></div>
            </div>
        `;

        // Make it fill the center area
        this.layout.mainOutput.element.style.position = 'absolute';
        this.layout.mainOutput.element.style.left = '200px';
        this.layout.mainOutput.element.style.top = '50px';
        this.layout.mainOutput.element.style.width = 'calc(100vw - 200px)';
        this.layout.mainOutput.element.style.height = 'calc(100vh - 100px)';
        this.layout.mainOutput.element.style.border = 'none';
        this.layout.mainOutput.element.style.backgroundColor = 'transparent';
        this.layout.mainOutput.headerElement.style.display = 'none';

        this.components.mainOutput = this.layout.mainOutput;
    }

    createCommandInput() {
        // Create command input area
        this.layout.commandInput = document.createElement('div');
        this.layout.commandInput.id = 'mudlet-command-input';
        this.layout.commandInput.className = 'mudlet-command-input';
        this.layout.commandInput.innerHTML = `
            <div class="mudlet-command-prompt">> </div>
            <input type="text" id="command-input" placeholder="Enter command..." autocomplete="off">
        `;

        this.commandAreaElement.appendChild(this.layout.commandInput);

        // Setup command input functionality
        const input = this.layout.commandInput.querySelector('#command-input');
        input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                this.sendCommand(input.value);
                input.value = '';
            } else if (e.key === 'ArrowUp') {
                // Command history
                e.preventDefault();
                this.showPreviousCommand();
            } else if (e.key === 'ArrowDown') {
                // Command history
                e.preventDefault();
                this.showNextCommand();
            }
        });

        // Focus input on click anywhere in command area
        this.layout.commandInput.addEventListener('click', () => {
            input.focus();
        });

        this.components.commandInput = input;
    }

    createStatusGauges() {
        // Create standard Mudlet status gauges
        const gauges = [
            { id: 'health', label: 'Health', color: '#ff4444', max: 100 },
            { id: 'mana', label: 'Mana', color: '#4444ff', max: 100 },
            { id: 'fatigue', label: 'Fatigue', color: '#44ff44', max: 100 },
            { id: 'spirit', label: 'Spirit', color: '#ffff44', max: 100 }
        ];

        gauges.forEach((gaugeConfig, index) => {
            const gauge = new MudletGauge(`status_${gaugeConfig.id}`, {
                x: 10 + (index * 120),
                y: 5,
                width: 110,
                height: 20,
                min: 0,
                max: gaugeConfig.max,
                current: gaugeConfig.max,
                color: gaugeConfig.color,
                text: gaugeConfig.label,
                draggable: false
            });

            this.layout.statusGauges.push(gauge);
            this.statusBarElement.appendChild(gauge.element);
            this.components[`status_${gaugeConfig.id}`] = gauge;
        });

        // Character info labels
        const infoLabels = [
            { id: 'character_name', text: 'Character: Unknown', x: 500, y: 5 },
            { id: 'room_name', text: 'Room: Unknown', x: 500, y: 25 },
            { id: 'time_info', text: 'Time: Unknown', x: 700, y: 5 }
        ];

        infoLabels.forEach(labelConfig => {
            const label = new MudletLabel(`info_${labelConfig.id}`, {
                text: labelConfig.text,
                x: labelConfig.x,
                y: labelConfig.y,
                fontSize: 12,
                align: 'left',
                draggable: false
            });

            this.statusBarElement.appendChild(label.element);
            this.components[`info_${labelConfig.id}`] = label;
        });
    }

    createSidebar() {
        // Create sidebar with common buttons and info
        this.layout.sidebar = document.createElement('div');
        this.layout.sidebar.id = 'mudlet-sidebar-content';
        this.layout.sidebar.innerHTML = `
            <div class="mudlet-sidebar-section">
                <h4>Quick Actions</h4>
                <div class="mudlet-button-grid">
                    <button class="mudlet-sidebar-btn" id="btn-inventory">Inventory</button>
                    <button class="mudlet-sidebar-btn" id="btn-equipment">Equipment</button>
                    <button class="mudlet-sidebar-btn" id="btn-skills">Skills</button>
                    <button class="mudlet-sidebar-btn" id="btn-spells">Spells</button>
                    <button class="mudlet-sidebar-btn" id="btn-quests">Quests</button>
                    <button class="mudlet-sidebar-btn" id="btn-map">Map</button>
                </div>
            </div>
            <div class="mudlet-sidebar-section">
                <h4>Active Windows</h4>
                <div id="active-windows-list"></div>
            </div>
            <div class="mudlet-sidebar-section">
                <h4>Script Packages</h4>
                <div id="script-packages-list"></div>
            </div>
        `;

        this.sidebarElement.appendChild(this.layout.sidebar);

        // Setup sidebar button events
        const buttons = this.layout.sidebar.querySelectorAll('.mudlet-sidebar-btn');
        buttons.forEach(button => {
            button.addEventListener('click', (e) => {
                this.handleSidebarButton(e.target.id);
            });
        });
    }

    setupResponsiveLayout() {
        // Handle window resize
        window.addEventListener('resize', () => {
            this.updateLayoutSizes();
        });

        // Setup mobile responsiveness
        if (window.innerWidth < 768) {
            this.enableMobileMode();
        }

        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            if (e.ctrlKey || e.metaKey) {
                switch(e.key) {
                    case 'e':
                        e.preventDefault();
                        this.openScriptEditor();
                        break;
                    case 'i':
                        e.preventDefault();
                        this.showInventory();
                        break;
                    case 'm':
                        e.preventDefault();
                        this.showMap();
                        break;
                }
            }
        });
    }

    updateLayoutSizes() {
        const sidebarWidth = this.sidebarElement.offsetWidth || 200;
        const statusHeight = this.statusBarElement.offsetHeight || 30;
        const commandHeight = this.commandAreaElement.offsetHeight || 40;

        // Update main output size
        if (this.layout.mainOutput) {
            this.layout.mainOutput.element.style.width = `calc(100vw - ${sidebarWidth}px)`;
            this.layout.mainOutput.element.style.height = `calc(100vh - ${50 + statusHeight + commandHeight}px)`;
        }
    }

    enableMobileMode() {
        // Mobile-specific adjustments
        this.container.classList.add('mobile-mode');
        this.sidebarElement.style.width = '50px'; // Collapsed sidebar
        this.sidebarElement.classList.add('collapsed');

        // Add toggle button for sidebar
        const toggleBtn = document.createElement('button');
        toggleBtn.id = 'sidebar-toggle';
        toggleBtn.textContent = '☰';
        toggleBtn.className = 'mudlet-sidebar-toggle';
        this.container.querySelector('.mudlet-top-bar').appendChild(toggleBtn);

        toggleBtn.addEventListener('click', () => {
            this.sidebarElement.classList.toggle('collapsed');
        });
    }

    // Command handling
    sendCommand(command) {
        if (!command.trim()) return;

        // Add to command history
        if (!this.commandHistory) this.commandHistory = [];
        this.commandHistory.push(command);
        this.historyIndex = this.commandHistory.length;

        // Send to Evennia
        if (window.Evennia && window.Evennia.msg) {
            window.Evennia.msg('text', command, {});
        }

        // Echo command to output
        this.addToOutput(`<div class="command-echo">> ${command}</div>`);
    }

    showPreviousCommand() {
        if (!this.commandHistory || this.commandHistory.length === 0) return;

        this.historyIndex = Math.max(0, this.historyIndex - 1);
        const input = this.components.commandInput;
        input.value = this.commandHistory[this.historyIndex];
    }

    showNextCommand() {
        if (!this.commandHistory) return;

        this.historyIndex = Math.min(this.commandHistory.length, this.historyIndex + 1);
        const input = this.components.commandInput;

        if (this.historyIndex === this.commandHistory.length) {
            input.value = '';
        } else {
            input.value = this.commandHistory[this.historyIndex];
        }
    }

    addToOutput(content) {
        const outputContent = document.getElementById('output-content');
        if (outputContent) {
            outputContent.insertAdjacentHTML('beforeend', content);
            outputContent.scrollTop = outputContent.scrollHeight;
        }
    }

    // Sidebar button handlers
    handleSidebarButton(buttonId) {
        switch(buttonId) {
            case 'btn-inventory':
                this.showInventory();
                break;
            case 'btn-equipment':
                this.showEquipment();
                break;
            case 'btn-skills':
                this.showSkills();
                break;
            case 'btn-spells':
                this.showSpells();
                break;
            case 'btn-quests':
                this.showQuests();
                break;
            case 'btn-map':
                this.showMap();
                break;
        }
    }

    showInventory() {
        this.createOrShowWindow('inventory', 'Inventory', 300, 400, `
            <div class="mudlet-window-content">
                <h3>Your Inventory</h3>
                <div id="inventory-list">Loading...</div>
            </div>
        `);
    }

    showEquipment() {
        this.createOrShowWindow('equipment', 'Equipment', 300, 400, `
            <div class="mudlet-window-content">
                <h3>Equipment</h3>
                <div id="equipment-list">Loading...</div>
            </div>
        `);
    }

    showSkills() {
        this.createOrShowWindow('skills', 'Skills', 400, 500, `
            <div class="mudlet-window-content">
                <h3>Your Skills</h3>
                <div id="skills-list">Loading...</div>
            </div>
        `);
    }

    showSpells() {
        this.createOrShowWindow('spells', 'Spells', 400, 500, `
            <div class="mudlet-window-content">
                <h3>Your Spells</h3>
                <div id="spells-list">Loading...</div>
            </div>
        `);
    }

    showQuests() {
        this.createOrShowWindow('quests', 'Quests', 500, 400, `
            <div class="mudlet-window-content">
                <h3>Active Quests</h3>
                <div id="quests-list">Loading...</div>
            </div>
        `);
    }

    showMap() {
        this.createOrShowWindow('map', 'World Map', 600, 500, `
            <div class="mudlet-window-content">
                <h3>World Map</h3>
                <div id="map-canvas" style="width: 100%; height: 400px; background: #2a2a2a; border: 1px solid #444;">
                    Map rendering not implemented yet
                </div>
            </div>
        `);
    }

    createOrShowWindow(id, title, width, height, content) {
        let window = this.components[id];

        if (!window) {
            // Create new window
            const x = Math.random() * (window.innerWidth - width - 200) + 200;
            const y = Math.random() * (window.innerHeight - height - 100) + 100;

            window = new MudletWindow(id, {
                title: title,
                x: x,
                y: y,
                width: width,
                height: height,
                resizable: true,
                dockable: true,
                minimizable: true,
                closable: true
            });

            window.addContent(content);
            this.components[id] = window;
            this.layout.floatingWindows.push(window);
        } else {
            // Show existing window
            window.show();
            window.element.style.zIndex = '1000';
        }
    }

    openScriptEditor() {
        // Will be implemented in script editor file
        if (window.MudletScriptEditor) {
            window.MudletScriptEditor.show();
        }
    }

    // Data update methods (called from WebSocket messages)
    updateGauge(gaugeId, current, max) {
        const gauge = this.components[`status_${gaugeId}`];
        if (gauge) {
            gauge.setValue(current, max);
        }
    }

    updateLabel(labelId, text) {
        const label = this.components[`info_${labelId}`];
        if (label) {
            label.setText(text);
        }
    }

    updateOutput(text) {
        this.addToOutput(`<div class="game-text">${text}</div>`);
    }

    // Layout persistence
    saveLayout() {
        const layout = {
            sidebarCollapsed: this.sidebarElement.classList.contains('collapsed'),
            windows: {}
        };

        for (const [id, component] of Object.entries(this.components)) {
            if (component instanceof MudletWindow && component !== this.layout.mainOutput) {
                layout.windows[id] = component.saveState();
            }
        }

        localStorage.setItem('mudlet_layout', JSON.stringify(layout));
    }

    loadLayout() {
        const saved = localStorage.getItem('mudlet_layout');
        if (saved) {
            try {
                const layout = JSON.parse(saved);
                if (layout.sidebarCollapsed) {
                    this.sidebarElement.classList.add('collapsed');
                }
                // Windows will be restored when created
            } catch (e) {
                console.warn('Failed to load layout:', e);
            }
        }
    }

    // Cleanup
    destroy() {
        this.saveLayout();

        // Destroy all components
        for (const component of Object.values(this.components)) {
            if (component.destroy) {
                component.destroy();
            }
        }

        // Remove container
        if (this.container && this.container.parentNode) {
            this.container.parentNode.removeChild(this.container);
        }
    }
}

// Auto-initialize when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    if (!window.MudletInterface) {
        window.MudletInterface = new MudletInterface();
    }
});

// Export for module use
if (typeof module !== 'undefined' && module.exports) {
    module.exports = MudletInterface;
}