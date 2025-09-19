/**
 * Mudlet-compatible WebSocket Client for Evennia
 * Main client implementation that extends Evennia's webclient with Mudlet features
 */

class MudletClient {
    constructor() {
        this.websocket = null;
        this.isConnected = false;
        this.sessionId = null;
        this.messageHandlers = new Map();
        this.mudletProtocol = new MudletProtocol(this);

        this.initializeEventHandlers();
        this.initializeUI();
    }

    initializeEventHandlers() {
        // WebSocket connection management
        document.addEventListener('DOMContentLoaded', () => {
            this.connect();
        });

        window.addEventListener('beforeunload', () => {
            this.disconnect();
        });

        // Input handling
        const inputField = document.getElementById('inputfield');
        const inputSend = document.getElementById('inputsend');

        if (inputField && inputSend) {
            inputSend.addEventListener('click', () => {
                this.sendCommand(inputField.value);
                inputField.value = '';
            });

            inputField.addEventListener('keypress', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendCommand(inputField.value);
                    inputField.value = '';
                }
            });
        }

        // Direction buttons
        document.querySelectorAll('.mudlet-btn-direction').forEach(btn => {
            btn.addEventListener('click', () => {
                const direction = btn.dataset.direction;
                if (direction) {
                    this.sendCommand(direction);
                }
            });
        });

        // Action buttons
        document.querySelectorAll('.mudlet-btn-action').forEach(btn => {
            btn.addEventListener('click', () => {
                const action = btn.dataset.action;
                if (action) {
                    this.sendCommand(action);
                }
            });
        });
    }

    initializeUI() {
        // Initialize gauges
        this.initializeGauges();

        // Initialize mini-consoles
        this.initializeMiniConsoles();

        // Initialize toolbar
        this.initializeToolbar();

        // Load saved state
        this.loadClientState();
    }

    initializeGauges() {
        // Health gauge
        const healthGauge = document.getElementById('mudlet-health-gauge');
        if (healthGauge) {
            this.healthGauge = new MudletGauge('health-gauge', {
                ...healthGauge.dataset,
                parent: 'mudlet-left-sidebar'
            });
        }

        // Mana gauge
        const manaGauge = document.getElementById('mudlet-mana-gauge');
        if (manaGauge) {
            this.manaGauge = new MudletGauge('mana-gauge', {
                ...manaGauge.dataset,
                parent: 'mudlet-left-sidebar'
            });
        }

        // Move gauge
        const moveGauge = document.getElementById('mudlet-move-gauge');
        if (moveGauge) {
            this.moveGauge = new MudletGauge('move-gauge', {
                ...moveGauge.dataset,
                parent: 'mudlet-left-sidebar'
            });
        }
    }

    initializeMiniConsoles() {
        // Toggle buttons for mini-consoles
        document.querySelectorAll('.mudlet-mini-console-toggle').forEach(btn => {
            btn.addEventListener('click', () => {
                const console = btn.dataset.console;
                this.toggleMiniConsole(console);
            });
        });
    }

    initializeToolbar() {
        // Theme button
        const themeBtn = document.getElementById('mudlet-theme-btn');
        if (themeBtn) {
            themeBtn.addEventListener('click', () => {
                this.showThemeModal();
            });
        }

        // Layout button
        const layoutBtn = document.getElementById('mudlet-layout-btn');
        if (layoutBtn) {
            layoutBtn.addEventListener('click', () => {
                this.showLayoutModal();
            });
        }

        // Settings button
        const settingsBtn = document.getElementById('mudlet-settings-btn');
        if (settingsBtn) {
            settingsBtn.addEventListener('click', () => {
                this.showSettingsModal();
            });
        }
    }

    connect() {
        // Get connection parameters from Evennia's webclient
        if (window.Evennia && window.Evennia.webclient) {
            this.websocket = window.Evennia.webclient.websocket;
            this.sessionId = window.Evennia.webclient.sessionId;
            this.isConnected = true;

            // Register Mudlet message handlers
            this.registerMessageHandlers();

            this.updateConnectionStatus(true);
        } else {
            console.warn('Evennia webclient not found, Mudlet features disabled');
        }
    }

    disconnect() {
        this.isConnected = false;
        this.updateConnectionStatus(false);
        this.saveClientState();
    }

    registerMessageHandlers() {
        // Register handlers for Mudlet-specific messages
        this.messageHandlers.set('mudlet_message', this.handleMudletMessage.bind(this));
        this.messageHandlers.set('gmcp', this.handleGMCPMessage.bind(this));
        this.messageHandlers.set('batch_update', this.handleBatchUpdate.bind(this));
        this.messageHandlers.set('compressed_batch_update', this.handleCompressedBatchUpdate.bind(this));

        // Register with Evennia's message system
        if (window.Evennia && window.Evennia.msg) {
            Object.keys(this.messageHandlers).forEach(type => {
                window.Evennia.msg.subscribe(type, this.messageHandlers.get(type));
            });
        }
    }

    sendCommand(command) {
        if (!command.trim()) return;

        if (this.mudletProtocol) {
            this.mudletProtocol.sendCommand(command);
        } else if (this.websocket && this.websocket.send) {
            // Fallback to standard Evennia command
            this.websocket.send(JSON.stringify(['text', [command], {}]));
        }

        // Add to command history
        this.addToCommandHistory(command);
    }

    handleMudletMessage(data) {
        const { command, data: messageData } = data;

        switch (command) {
            case 'gui_element_created':
                this.handleGUIElementCreated(messageData);
                break;
            case 'gui_element_updated':
                this.handleGUIElementUpdated(messageData);
                break;
            case 'gui_element_deleted':
                this.handleGUIElementDeleted(messageData);
                break;
            case 'window_created':
                this.handleWindowCreated(messageData);
                break;
            case 'script_package_synced':
                this.handleScriptPackageSynced(messageData);
                break;
            case 'script_version_updated':
                this.handleScriptVersionUpdated(messageData);
                break;
            case 'interpolation_enabled':
                this.handleInterpolationEnabled(messageData);
                break;
            case 'interpolation_disabled':
                this.handleInterpolationDisabled(messageData);
                break;
            default:
                console.log('Unhandled Mudlet message:', command, messageData);
        }
    }

    handleGMCPMessage(data) {
        if (this.mudletProtocol) {
            this.mudletProtocol.handleGMCPMessage(data);
        }
    }

    handleBatchUpdate(data) {
        const { updates } = data;
        this.processBatchUpdates(updates);
    }

    handleCompressedBatchUpdate(data) {
        const { data: compressedData } = data;
        // Decompress the data (simplified - would need actual decompression)
        const updates = JSON.parse(compressedData);
        this.processBatchUpdates(updates);
    }

    processBatchUpdates(updates) {
        updates.forEach(update => {
            const { id, property, value } = update;
            this.updateGUIElement(id, property, value);
        });
    }

    handleGUIElementCreated(data) {
        // Handle creation of GUI elements from server
        const { element_id, element_type, properties } = data;
        console.log(`GUI element created: ${element_id} (${element_type})`);
    }

    handleGUIElementUpdated(data) {
        // Handle updates to GUI elements
        const { element_id, properties } = data;
        Object.entries(properties).forEach(([property, value]) => {
            this.updateGUIElement(element_id, property, value);
        });
    }

    handleGUIElementDeleted(data) {
        // Handle deletion of GUI elements
        const { element_id } = data;
        const element = document.getElementById(element_id);
        if (element) {
            element.remove();
        }
    }

    handleWindowCreated(data) {
        // Handle window creation
        const { window_id, properties } = data;
        console.log(`Window created: ${window_id}`);
    }

    handleScriptPackageSynced(data) {
        // Handle script package synchronization
        const { package_id, package_data } = data;
        console.log(`Script package synced: ${package_id}`);
    }

    handleScriptVersionUpdated(data) {
        // Handle script version updates
        const { script_id, new_version, content, hot_reload } = data;
        console.log(`Script updated: ${script_id} to v${new_version}`);

        if (hot_reload) {
            this.reloadScript(script_id, content);
        }
    }

    handleInterpolationEnabled(data) {
        // Enable interpolation for specified elements
        const { enabled_elements } = data;
        console.log('Interpolation enabled for:', enabled_elements);
    }

    handleInterpolationDisabled(data) {
        // Disable interpolation
        const { disabled_elements } = data;
        console.log('Interpolation disabled for:', disabled_elements);
    }

    updateGUIElement(elementId, property, value) {
        const element = document.getElementById(elementId);
        if (!element) return;

        switch (property) {
            case 'text':
                element.textContent = value;
                break;
            case 'value':
                if (element.type === 'range' || element.type === 'number') {
                    element.value = value;
                }
                break;
            case 'visible':
                element.style.display = value ? 'block' : 'none';
                break;
            case 'color':
                element.style.color = value;
                break;
            case 'backgroundColor':
                element.style.backgroundColor = value;
                break;
            default:
                element.setAttribute(`data-${property}`, value);
        }
    }

    toggleMiniConsole(consoleName) {
        const consoleElement = document.getElementById(`mudlet-${consoleName}-console`);
        if (consoleElement) {
            const isVisible = consoleElement.style.display !== 'none';
            consoleElement.style.display = isVisible ? 'none' : 'block';
        }
    }

    showThemeModal() {
        const modal = document.getElementById('mudlet-theme-modal');
        if (modal) {
            modal.style.display = 'block';
        }
    }

    showLayoutModal() {
        const modal = document.getElementById('mudlet-layout-modal');
        if (modal) {
            modal.style.display = 'block';
        }
    }

    showSettingsModal() {
        // Settings modal would be implemented here
        console.log('Settings modal not implemented yet');
    }

    updateConnectionStatus(connected) {
        const statusElement = document.getElementById('mudlet-connection-status');
        const indicator = document.getElementById('mudlet-connection-indicator');

        if (statusElement) {
            statusElement.textContent = connected ? 'Connected' : 'Disconnected';
        }

        if (indicator) {
            indicator.className = connected ? 'connected' : 'disconnected';
        }
    }

    addToCommandHistory(command) {
        // Store command in history (could be persisted to localStorage)
        if (!this.commandHistory) {
            this.commandHistory = [];
        }

        this.commandHistory.push({
            command: command,
            timestamp: Date.now()
        });

        // Keep only last 100 commands
        if (this.commandHistory.length > 100) {
            this.commandHistory.shift();
        }

        // Save to localStorage
        localStorage.setItem('mudlet_command_history', JSON.stringify(this.commandHistory));
    }

    reloadScript(scriptId, content) {
        // Reload a script dynamically
        try {
            // Remove old script if it exists
            const oldScript = document.querySelector(`script[data-script-id="${scriptId}"]`);
            if (oldScript) {
                oldScript.remove();
            }

            // Create new script element
            const script = document.createElement('script');
            script.textContent = content;
            script.setAttribute('data-script-id', scriptId);
            document.head.appendChild(script);

            console.log(`Reloaded script: ${scriptId}`);
        } catch (e) {
            console.error(`Failed to reload script ${scriptId}:`, e);
        }
    }

    saveClientState() {
        const state = {
            commandHistory: this.commandHistory || [],
            uiState: {
                theme: document.documentElement.getAttribute('data-theme') || 'dark',
                layout: this.getCurrentLayout()
            },
            timestamp: Date.now()
        };

        localStorage.setItem('mudlet_client_state', JSON.stringify(state));
    }

    loadClientState() {
        try {
            const saved = localStorage.getItem('mudlet_client_state');
            if (saved) {
                const state = JSON.parse(saved);

                // Restore command history
                this.commandHistory = state.commandHistory || [];

                // Restore UI state
                if (state.uiState) {
                    if (state.uiState.theme) {
                        document.documentElement.setAttribute('data-theme', state.uiState.theme);
                    }
                    if (state.uiState.layout) {
                        this.restoreLayout(state.uiState.layout);
                    }
                }
            }
        } catch (e) {
            console.warn('Failed to load client state:', e);
        }
    }

    getCurrentLayout() {
        // Get current layout state
        const layout = {};

        // Get sidebar widths
        const leftSidebar = document.getElementById('mudlet-left-sidebar');
        const rightSidebar = document.getElementById('mudlet-right-sidebar');

        if (leftSidebar) {
            layout.leftSidebarWidth = leftSidebar.offsetWidth;
        }
        if (rightSidebar) {
            layout.rightSidebarWidth = rightSidebar.offsetWidth;
        }

        return layout;
    }

    restoreLayout(layout) {
        // Restore layout from saved state
        if (layout.leftSidebarWidth) {
            const leftSidebar = document.getElementById('mudlet-left-sidebar');
            if (leftSidebar) {
                leftSidebar.style.width = layout.leftSidebarWidth + 'px';
            }
        }

        if (layout.rightSidebarWidth) {
            const rightSidebar = document.getElementById('mudlet-right-sidebar');
            if (rightSidebar) {
                rightSidebar.style.width = layout.rightSidebarWidth + 'px';
            }
        }
    }
}

// Initialize Mudlet client when DOM is ready
let mudletClient;
document.addEventListener('DOMContentLoaded', () => {
    mudletClient = new MudletClient();
    window.MudletClient = mudletClient;
});