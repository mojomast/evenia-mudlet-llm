/**
 * Mudlet-style GUI Components for Evennia Web Client
 * Provides modular, drag-and-drop capable GUI elements compatible with Mudlet
 */

// Global component registry for state management
window.MudletComponents = {
    components: new Map(),
    register: function(id, component) {
        this.components.set(id, component);
    },
    unregister: function(id) {
        this.components.delete(id);
    },
    get: function(id) {
        return this.components.get(id);
    },
    saveState: function() {
        const state = {};
        for (const [id, component] of this.components) {
            if (component.saveState) {
                state[id] = component.saveState();
            }
        }
        localStorage.setItem('mudlet_components_state', JSON.stringify(state));
    },
    loadState: function() {
        const saved = localStorage.getItem('mudlet_components_state');
        if (saved) {
            try {
                const state = JSON.parse(saved);
                for (const [id, componentState] of Object.entries(state)) {
                    const component = this.get(id);
                    if (component && component.loadState) {
                        component.loadState(componentState);
                    }
                }
            } catch (e) {
                console.warn('Failed to load component state:', e);
            }
        }
    }
};

/**
 * Base Component Class
 * Provides common functionality for all GUI components
 */
class MudletComponent {
    constructor(id, properties = {}) {
        this.id = id;
        this.properties = {
            x: 0,
            y: 0,
            width: 100,
            height: 50,
            visible: true,
            draggable: true,
            resizable: false,
            ...properties
        };
        this.element = null;
        this.isDragging = false;
        this.dragOffset = { x: 0, y: 0 };
        this.callbacks = {};

        this.createElement();
        this.setupEventHandlers();
        window.MudletComponents.register(id, this);
    }

    createElement() {
        this.element = document.createElement('div');
        this.element.id = this.id;
        this.element.className = 'mudlet-component';
        this.element.style.position = 'absolute';
        this.updatePosition();
        this.updateSize();
        this.updateVisibility();

        // Add to DOM
        document.body.appendChild(this.element);
    }

    updatePosition() {
        this.element.style.left = this.properties.x + 'px';
        this.element.style.top = this.properties.y + 'px';
    }

    updateSize() {
        this.element.style.width = this.properties.width + 'px';
        this.element.style.height = this.properties.height + 'px';
    }

    updateVisibility() {
        this.element.style.display = this.properties.visible ? 'block' : 'none';
    }

    setupEventHandlers() {
        if (this.properties.draggable) {
            this.element.addEventListener('mousedown', this.handleMouseDown.bind(this));
            document.addEventListener('mousemove', this.handleMouseMove.bind(this));
            document.addEventListener('mouseup', this.handleMouseUp.bind(this));
        }

        // Add touch support for mobile
        if (this.properties.draggable) {
            this.element.addEventListener('touchstart', this.handleTouchStart.bind(this));
            document.addEventListener('touchmove', this.handleTouchMove.bind(this));
            document.addEventListener('touchend', this.handleTouchEnd.bind(this));
        }
    }

    handleMouseDown(event) {
        if (event.target !== this.element) return; // Only drag on the component itself

        this.isDragging = true;
        this.dragOffset.x = event.clientX - this.properties.x;
        this.dragOffset.y = event.clientY - this.properties.y;
        this.element.style.cursor = 'grabbing';
        this.element.style.zIndex = '1000';

        event.preventDefault();
        this.trigger('dragstart', { event });
    }

    handleMouseMove(event) {
        if (!this.isDragging) return;

        const newX = event.clientX - this.dragOffset.x;
        const newY = event.clientY - this.dragOffset.y;

        this.moveTo(newX, newY);
        this.trigger('drag', { x: newX, y: newY, event });
    }

    handleMouseUp(event) {
        if (!this.isDragging) return;

        this.isDragging = false;
        this.element.style.cursor = '';
        this.element.style.zIndex = '';
        this.trigger('dragend', { event });
        window.MudletComponents.saveState();
    }

    handleTouchStart(event) {
        if (event.touches.length !== 1) return;

        const touch = event.touches[0];
        this.isDragging = true;
        this.dragOffset.x = touch.clientX - this.properties.x;
        this.dragOffset.y = touch.clientY - this.properties.y;

        event.preventDefault();
        this.trigger('dragstart', { event });
    }

    handleTouchMove(event) {
        if (!this.isDragging || event.touches.length !== 1) return;

        const touch = event.touches[0];
        const newX = touch.clientX - this.dragOffset.x;
        const newY = touch.clientY - this.dragOffset.y;

        this.moveTo(newX, newY);
        this.trigger('drag', { x: newX, y: newY, event });
        event.preventDefault();
    }

    handleTouchEnd(event) {
        if (!this.isDragging) return;

        this.isDragging = false;
        this.trigger('dragend', { event });
        window.MudletComponents.saveState();
    }

    moveTo(x, y) {
        this.properties.x = Math.max(0, x); // Prevent going off-screen left
        this.properties.y = Math.max(0, y); // Prevent going off-screen top
        this.updatePosition();
    }

    resize(width, height) {
        this.properties.width = Math.max(50, width);
        this.properties.height = Math.max(20, height);
        this.updateSize();
    }

    show() {
        this.properties.visible = true;
        this.updateVisibility();
    }

    hide() {
        this.properties.visible = false;
        this.updateVisibility();
    }

    on(event, callback) {
        if (!this.callbacks[event]) {
            this.callbacks[event] = [];
        }
        this.callbacks[event].push(callback);
    }

    trigger(event, data = {}) {
        if (this.callbacks[event]) {
            this.callbacks[event].forEach(callback => callback(data));
        }
    }

    saveState() {
        return {
            x: this.properties.x,
            y: this.properties.y,
            width: this.properties.width,
            height: this.properties.height,
            visible: this.properties.visible
        };
    }

    loadState(state) {
        if (state.x !== undefined) this.properties.x = state.x;
        if (state.y !== undefined) this.properties.y = state.y;
        if (state.width !== undefined) this.properties.width = state.width;
        if (state.height !== undefined) this.properties.height = state.height;
        if (state.visible !== undefined) this.properties.visible = state.visible;

        this.updatePosition();
        this.updateSize();
        this.updateVisibility();
    }

    destroy() {
        if (this.element && this.element.parentNode) {
            this.element.parentNode.removeChild(this.element);
        }
        window.MudletComponents.unregister(this.id);
    }
}

/**
 * Mudlet Window Component
 * Resizable and dockable window container
 */
class MudletWindow extends MudletComponent {
    constructor(id, properties = {}) {
        super(id, {
            title: 'Window',
            resizable: true,
            dockable: true,
            minimizable: true,
            closable: true,
            ...properties
        });

        this.isMinimized = false;
        this.originalSize = { width: this.properties.width, height: this.properties.height };
        this.isResizing = false;
        this.resizeHandle = null;
    }

    createElement() {
        super.createElement();

        // Create window structure
        this.element.className += ' mudlet-window';
        this.element.innerHTML = `
            <div class="mudlet-window-header">
                <div class="mudlet-window-title">${this.properties.title}</div>
                <div class="mudlet-window-controls">
                    ${this.properties.minimizable ? '<button class="mudlet-window-minimize">_</button>' : ''}
                    ${this.properties.closable ? '<button class="mudlet-window-close">×</button>' : ''}
                </div>
            </div>
            <div class="mudlet-window-content"></div>
            ${this.properties.resizable ? '<div class="mudlet-window-resize-handle"></div>' : ''}
        `;

        // Get references to elements
        this.headerElement = this.element.querySelector('.mudlet-window-header');
        this.contentElement = this.element.querySelector('.mudlet-window-content');
        this.resizeHandle = this.element.querySelector('.mudlet-window-resize-handle');

        // Setup window-specific event handlers
        this.setupWindowEventHandlers();
    }

    setupWindowEventHandlers() {
        // Header controls
        const minimizeBtn = this.element.querySelector('.mudlet-window-minimize');
        const closeBtn = this.element.querySelector('.mudlet-window-close');

        if (minimizeBtn) {
            minimizeBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                this.toggleMinimize();
            });
        }

        if (closeBtn) {
            closeBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                this.close();
            });
        }

        // Make header draggable (but not the controls)
        this.headerElement.addEventListener('mousedown', (e) => {
            if (!e.target.classList.contains('mudlet-window-controls') &&
                !e.target.closest('.mudlet-window-controls')) {
                this.handleMouseDown(e);
            }
        });

        // Resize handle
        if (this.resizeHandle) {
            this.resizeHandle.addEventListener('mousedown', this.handleResizeStart.bind(this));
            document.addEventListener('mousemove', this.handleResizeMove.bind(this));
            document.addEventListener('mouseup', this.handleResizeEnd.bind(this));
        }
    }

    handleResizeStart(event) {
        this.isResizing = true;
        this.resizeStartPos = { x: event.clientX, y: event.clientY };
        this.resizeStartSize = { width: this.properties.width, height: this.properties.height };
        event.preventDefault();
    }

    handleResizeMove(event) {
        if (!this.isResizing) return;

        const deltaX = event.clientX - this.resizeStartPos.x;
        const deltaY = event.clientY - this.resizeStartPos.y;

        const newWidth = this.resizeStartSize.width + deltaX;
        const newHeight = this.resizeStartSize.height + deltaY;

        this.resize(newWidth, newHeight);
    }

    handleResizeEnd(event) {
        if (!this.isResizing) return;
        this.isResizing = false;
        window.MudletComponents.saveState();
    }

    toggleMinimize() {
        this.isMinimized = !this.isMinimized;

        if (this.isMinimized) {
            this.originalSize = { width: this.properties.width, height: this.properties.height };
            this.resize(this.properties.width, 30); // Keep header height
            this.contentElement.style.display = 'none';
            this.element.classList.add('minimized');
        } else {
            this.resize(this.originalSize.width, this.originalSize.height);
            this.contentElement.style.display = 'block';
            this.element.classList.remove('minimized');
        }

        this.trigger('minimize', { minimized: this.isMinimized });
        window.MudletComponents.saveState();
    }

    close() {
        this.hide();
        this.trigger('close');
        window.MudletComponents.saveState();
    }

    setTitle(title) {
        this.properties.title = title;
        const titleElement = this.element.querySelector('.mudlet-window-title');
        if (titleElement) {
            titleElement.textContent = title;
        }
    }

    addContent(content) {
        if (typeof content === 'string') {
            this.contentElement.innerHTML = content;
        } else if (content instanceof Node) {
            this.contentElement.appendChild(content);
        }
    }

    saveState() {
        return {
            ...super.saveState(),
            title: this.properties.title,
            minimized: this.isMinimized,
            originalSize: this.originalSize
        };
    }

    loadState(state) {
        super.loadState(state);
        if (state.title !== undefined) this.setTitle(state.title);
        if (state.minimized !== undefined && state.minimized !== this.isMinimized) {
            this.toggleMinimize();
        }
        if (state.originalSize) this.originalSize = state.originalSize;
    }
}

/**
 * Mudlet Gauge Component
 * Progress bar for health, mana, etc.
 */
class MudletGauge extends MudletComponent {
    constructor(id, properties = {}) {
        super(id, {
            min: 0,
            max: 100,
            current: 0,
            color: '#ff0000',
            backgroundColor: '#333333',
            text: '',
            orientation: 'horizontal', // 'horizontal' or 'vertical'
            ...properties
        });

        this.createGaugeElement();
    }

    createGaugeElement() {
        this.element.className += ' mudlet-gauge';
        this.element.innerHTML = `
            <div class="mudlet-gauge-background">
                <div class="mudlet-gauge-fill"></div>
            </div>
            <div class="mudlet-gauge-text"></div>
        `;

        this.backgroundElement = this.element.querySelector('.mudlet-gauge-background');
        this.fillElement = this.element.querySelector('.mudlet-gauge-fill');
        this.textElement = this.element.querySelector('.mudlet-gauge-text');

        this.updateGauge();
    }

    updateGauge() {
        const percentage = Math.min(100, Math.max(0,
            ((this.properties.current - this.properties.min) /
             (this.properties.max - this.properties.min)) * 100
        ));

        this.fillElement.style.width = this.properties.orientation === 'horizontal' ? percentage + '%' : '100%';
        this.fillElement.style.height = this.properties.orientation === 'vertical' ? percentage + '%' : '100%';
        this.fillElement.style.backgroundColor = this.properties.color;
        this.backgroundElement.style.backgroundColor = this.properties.backgroundColor;

        if (this.properties.text) {
            this.textElement.textContent = this.properties.text;
            this.textElement.style.display = 'block';
        } else {
            this.textElement.style.display = 'none';
        }
    }

    setValue(current, max = null) {
        this.properties.current = current;
        if (max !== null) this.properties.max = max;
        this.updateGauge();
        this.trigger('change', { current: this.properties.current, max: this.properties.max });
    }

    setColor(color) {
        this.properties.color = color;
        this.updateGauge();
    }

    setText(text) {
        this.properties.text = text;
        this.updateGauge();
    }

    saveState() {
        return {
            ...super.saveState(),
            min: this.properties.min,
            max: this.properties.max,
            current: this.properties.current,
            color: this.properties.color,
            text: this.properties.text
        };
    }

    loadState(state) {
        super.loadState(state);
        if (state.min !== undefined) this.properties.min = state.min;
        if (state.max !== undefined) this.properties.max = state.max;
        if (state.current !== undefined) this.properties.current = state.current;
        if (state.color !== undefined) this.properties.color = state.color;
        if (state.text !== undefined) this.properties.text = state.text;
        this.updateGauge();
    }
}

/**
 * Mudlet Label Component
 * Text display element
 */
class MudletLabel extends MudletComponent {
    constructor(id, properties = {}) {
        super(id, {
            text: '',
            fontSize: 14,
            color: '#ffffff',
            backgroundColor: 'transparent',
            align: 'left', // 'left', 'center', 'right'
            ...properties
        });

        this.createLabelElement();
    }

    createLabelElement() {
        this.element.className += ' mudlet-label';
        this.element.textContent = this.properties.text;
        this.updateLabelStyle();
    }

    updateLabelStyle() {
        this.element.style.fontSize = this.properties.fontSize + 'px';
        this.element.style.color = this.properties.color;
        this.element.style.backgroundColor = this.properties.backgroundColor;
        this.element.style.textAlign = this.properties.align;
    }

    setText(text) {
        this.properties.text = text;
        this.element.textContent = text;
        this.trigger('change', { text });
    }

    setColor(color) {
        this.properties.color = color;
        this.updateLabelStyle();
    }

    setFontSize(size) {
        this.properties.fontSize = size;
        this.updateLabelStyle();
    }

    saveState() {
        return {
            ...super.saveState(),
            text: this.properties.text,
            color: this.properties.color,
            fontSize: this.properties.fontSize
        };
    }

    loadState(state) {
        super.loadState(state);
        if (state.text !== undefined) this.setText(state.text);
        if (state.color !== undefined) this.properties.color = state.color;
        if (state.fontSize !== undefined) this.properties.fontSize = state.fontSize;
        this.updateLabelStyle();
    }
}

/**
 * Mudlet Button Component
 * Interactive button with callback support
 */
class MudletButton extends MudletComponent {
    constructor(id, properties = {}) {
        super(id, {
            text: 'Button',
            fontSize: 14,
            color: '#ffffff',
            backgroundColor: '#444444',
            hoverColor: '#666666',
            activeColor: '#222222',
            callback: null,
            hotkey: null,
            ...properties
        });

        this.createButtonElement();
        this.setupButtonEvents();
    }

    createButtonElement() {
        this.element.className += ' mudlet-button';
        this.element.textContent = this.properties.text;
        this.element.style.fontSize = this.properties.fontSize + 'px';
        this.element.style.color = this.properties.color;
        this.element.style.backgroundColor = this.properties.backgroundColor;
        this.element.style.border = '1px solid #888';
        this.element.style.cursor = 'pointer';
        this.element.style.userSelect = 'none';
    }

    setupButtonEvents() {
        this.element.addEventListener('click', (e) => {
            e.stopPropagation();
            this.trigger('click', { event: e });
            if (this.properties.callback) {
                this.properties.callback(e);
            }
        });

        this.element.addEventListener('mouseenter', () => {
            this.element.style.backgroundColor = this.properties.hoverColor;
        });

        this.element.addEventListener('mouseleave', () => {
            this.element.style.backgroundColor = this.properties.backgroundColor;
        });

        this.element.addEventListener('mousedown', () => {
            this.element.style.backgroundColor = this.properties.activeColor;
        });

        this.element.addEventListener('mouseup', () => {
            this.element.style.backgroundColor = this.properties.hoverColor;
        });

        // Hotkey support
        if (this.properties.hotkey) {
            document.addEventListener('keydown', (e) => {
                if (e.key === this.properties.hotkey || e.code === this.properties.hotkey) {
                    this.element.click();
                }
            });
        }
    }

    setText(text) {
        this.properties.text = text;
        this.element.textContent = text;
    }

    setCallback(callback) {
        this.properties.callback = callback;
    }

    saveState() {
        return {
            ...super.saveState(),
            text: this.properties.text
        };
    }

    loadState(state) {
        super.loadState(state);
        if (state.text !== undefined) this.setText(state.text);
    }
}

// Auto-load component state on page load
document.addEventListener('DOMContentLoaded', function() {
    window.MudletComponents.loadState();
});

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { MudletComponent, MudletWindow, MudletGauge, MudletLabel, MudletButton };
}