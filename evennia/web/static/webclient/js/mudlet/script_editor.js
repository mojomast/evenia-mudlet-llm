/**
 * Integrated LUA Script Editor using CodeMirror
 * Features syntax highlighting, autocomplete, validation, error highlighting, and debugging tools
 */

class MudletScriptEditor {
    constructor(options = {}) {
        this.options = {
            container: document.body,
            mode: 'lua',
            theme: 'mudlet-dark',
            ...options
        };

        this.editor = null;
        this.window = null;
        this.currentFile = null;
        this.files = new Map(); // filename -> content
        this.breakpoints = new Set();
        this.debugMode = false;
        this.validationErrors = [];

        this.init();
    }

    init() {
        this.createEditorWindow();
        this.setupCodeMirror();
        this.setupEventHandlers();
        this.loadApiDefinitions();
        this.createToolbar();
    }

    createEditorWindow() {
        // Create editor window using our component system
        this.window = new MudletWindow('script_editor', {
            title: 'Script Editor',
            x: 100,
            y: 100,
            width: 800,
            height: 600,
            resizable: true,
            dockable: true,
            minimizable: true,
            closable: true
        });

        // Add editor content
        this.window.addContent(`
            <div class="script-editor-toolbar" id="editor-toolbar">
                <select id="file-selector">
                    <option value="">Select file...</option>
                </select>
                <button id="new-file-btn">New File</button>
                <button id="save-file-btn">Save</button>
                <button id="run-script-btn">Run</button>
                <button id="debug-btn">Debug</button>
                <button id="validate-btn">Validate</button>
            </div>
            <div class="script-editor-main">
                <div class="script-editor-files" id="file-tree"></div>
                <div class="script-editor-content">
                    <div id="codemirror-container"></div>
                    <div class="script-editor-output" id="editor-output"></div>
                </div>
            </div>
        `);

        // Get references
        this.toolbarElement = this.window.element.querySelector('#editor-toolbar');
        this.fileSelector = this.window.element.querySelector('#file-selector');
        this.fileTree = this.window.element.querySelector('#file-tree');
        this.editorContainer = this.window.element.querySelector('#codemirror-container');
        this.outputElement = this.window.element.querySelector('#editor-output');
    }

    setupCodeMirror() {
        // Initialize CodeMirror
        this.editor = CodeMirror(this.editorContainer, {
            mode: this.options.mode,
            theme: this.options.theme,
            lineNumbers: true,
            autoCloseBrackets: true,
            matchBrackets: true,
            indentUnit: 4,
            smartIndent: true,
            tabSize: 4,
            indentWithTabs: false,
            lineWrapping: true,
            foldGutter: true,
            gutters: ["CodeMirror-linenumbers", "CodeMirror-foldgutter", "breakpoints", "errors"],
            extraKeys: {
                "Ctrl-Space": "autocomplete",
                "Ctrl-S": () => this.saveCurrentFile(),
                "Ctrl-R": () => this.runScript(),
                "F5": () => this.toggleDebug(),
                "F9": () => this.toggleBreakpoint(),
                "Ctrl-F": "find",
                "Ctrl-G": "gotoLine"
            }
        });

        // Setup autocomplete
        this.setupAutocomplete();

        // Setup breakpoint functionality
        this.setupBreakpoints();

        // Load initial content
        this.editor.setValue('-- Welcome to the LUA Script Editor\n-- Start writing your Evennia/Mudlet scripts here\n\nprint("Hello, World!")\n');
    }

    setupAutocomplete() {
        // Define Evennia and Mudlet API functions for autocomplete
        this.apiDefinitions = {
            // Evennia API
            evennia: {
                send: 'evennia.send(message, target) - Send message to target',
                echo: 'evennia.echo(message) - Echo message to yourself',
                get_player_stat: 'evennia.get_player_stat(stat_name) - Get player stat',
                set_player_stat: 'evennia.set_player_stat(stat_name, value) - Set player stat',
                get_inventory: 'evennia.get_inventory() - Get player inventory',
                create_object: 'evennia.create_object(typeclass, location, key) - Create new object',
                get_current_room: 'evennia.get_current_room() - Get current room info',
                get_room_contents: 'evennia.get_room_contents() - Get room contents',
                get_room_exits: 'evennia.get_room_exits() - Get room exits',
                move_player: 'evennia.move_player(destination) - Move player',
                examine_object: 'evennia.examine_object(target) - Examine object',
                timer: 'evennia.timer(delay, callback, repeats) - Create timer',
                kill_timer: 'evennia.kill_timer(timer_id) - Remove timer',
                send_message: 'evennia.send_message(target_script, message_type, data) - Send inter-script message',
                on_message: 'evennia.on_message(message_type, handler_function) - Handle inter-script messages'
            },

            // Mudlet API (compatibility layer)
            tempTrigger: 'tempTrigger(pattern, script, expiry_time) - Create temporary trigger',
            permTrigger: 'permTrigger(name, parent, pattern, script) - Create permanent trigger',
            killTrigger: 'killTrigger(trigger_id) - Remove trigger',
            enableTrigger: 'enableTrigger(trigger_id) - Enable trigger',
            disableTrigger: 'disableTrigger(trigger_id) - Disable trigger',
            tempAlias: 'tempAlias(pattern, script, expiry_time) - Create temporary alias',
            permAlias: 'permAlias(name, parent, pattern, script) - Create permanent alias',
            killAlias: 'killAlias(alias_id) - Remove alias',
            enableAlias: 'enableAlias(alias_id) - Enable alias',
            disableAlias: 'disableAlias(alias_id) - Disable alias',
            tempTimer: 'tempTimer(time, script, repeats) - Create temporary timer',
            permTimer: 'permTimer(name, parent, time, script) - Create permanent timer',
            killTimer: 'killTimer(timer_id) - Remove timer',
            enableTimer: 'enableTimer(timer_id) - Enable timer',
            disableTimer: 'disableTimer(timer_id) - Disable timer',
            adjustTimer: 'adjustTimer(timer_id, new_time) - Adjust timer time',

            // GUI functions
            createLabel: 'createLabel(name, x, y, width, height, fillBackground) - Create label',
            moveWindow: 'moveWindow(name, x, y) - Move window',
            resizeWindow: 'resizeWindow(name, width, height) - Resize window',
            setLabelText: 'setLabelText(name, text) - Set label text',
            echo: 'echo(text, window_name) - Echo text to window',
            cecho: 'cecho(color_text, window_name) - Echo colored text',
            createGauge: 'createGauge(name, x, y, width, height, r, g, b) - Create gauge',
            setGaugeValue: 'setGaugeValue(name, current, max) - Set gauge value',
            moveGauge: 'moveGauge(name, x, y) - Move gauge',
            createButton: 'createButton(name, x, y, width, height, callback) - Create button',

            // Color functions
            fg: 'fg(color_name) - Set foreground color',
            bg: 'bg(color_name) - Set background color',
            cecho: 'cecho(color_coded_text) - Echo with color codes',
            decho: 'decho(decimal_color_text) - Echo with decimal colors',
            hecho: 'hecho(hex_color_text) - Echo with hex colors'
        };

        // Setup CodeMirror autocomplete
        CodeMirror.registerHelper('hint', 'lua', (editor) => {
            const cursor = editor.getCursor();
            const token = editor.getTokenAt(cursor);
            const start = token.start;
            const end = cursor.ch;
            const line = editor.getLine(cursor.line);
            const word = line.slice(start, end);

            const hints = this.getHints(word);

            return {
                list: hints,
                from: CodeMirror.Pos(cursor.line, start),
                to: CodeMirror.Pos(cursor.line, end)
            };
        });

        // Enable autocomplete on Ctrl+Space and when typing
        this.editor.on('inputRead', (cm, change) => {
            if (change.text[0].match(/[a-zA-Z_]/) && change.text.length === 1) {
                CodeMirror.commands.autocomplete(cm, null, { completeSingle: false });
            }
        });
    }

    getHints(word) {
        const hints = [];
        const lowerWord = word.toLowerCase();

        // Search through API definitions
        for (const category in this.apiDefinitions) {
            for (const func in this.apiDefinitions[category]) {
                if (func.toLowerCase().startsWith(lowerWord)) {
                    hints.push({
                        text: func,
                        displayText: `${func} - ${this.apiDefinitions[category][func].split(' - ')[0]}`,
                        hint: this.apiDefinitions[category][func]
                    });
                }
            }
        }

        // Add LUA keywords
        const luaKeywords = [
            'and', 'break', 'do', 'else', 'elseif', 'end', 'false', 'for', 'function',
            'if', 'in', 'local', 'nil', 'not', 'or', 'repeat', 'return', 'then', 'true',
            'until', 'while', 'goto'
        ];

        luaKeywords.forEach(keyword => {
            if (keyword.startsWith(lowerWord)) {
                hints.push({ text: keyword, displayText: keyword + ' (keyword)' });
            }
        });

        return hints;
    }

    setupBreakpoints() {
        // Add breakpoint gutter click handler
        this.editor.on('gutterClick', (cm, n) => {
            const info = cm.lineInfo(n);
            if (info.gutterMarkers && info.gutterMarkers.breakpoints) {
                this.removeBreakpoint(n);
            } else {
                this.addBreakpoint(n);
            }
        });
    }

    addBreakpoint(line) {
        this.breakpoints.add(line);
        this.editor.setGutterMarker(line, 'breakpoints',
            document.createTextNode('●')
        );
    }

    removeBreakpoint(line) {
        this.breakpoints.delete(line);
        this.editor.setGutterMarker(line, 'breakpoints', null);
    }

    toggleBreakpoint() {
        const cursor = this.editor.getCursor();
        const line = cursor.line;

        if (this.breakpoints.has(line)) {
            this.removeBreakpoint(line);
        } else {
            this.addBreakpoint(line);
        }
    }

    setupEventHandlers() {
        // Toolbar buttons
        this.window.element.querySelector('#new-file-btn').addEventListener('click', () => this.newFile());
        this.window.element.querySelector('#save-file-btn').addEventListener('click', () => this.saveCurrentFile());
        this.window.element.querySelector('#run-script-btn').addEventListener('click', () => this.runScript());
        this.window.element.querySelector('#debug-btn').addEventListener('click', () => this.toggleDebug());
        this.window.element.querySelector('#validate-btn').addEventListener('click', () => this.validateScript());

        // File selector
        this.fileSelector.addEventListener('change', (e) => this.loadFile(e.target.value));

        // Editor events
        this.editor.on('change', () => this.onEditorChange());
        this.editor.on('cursorActivity', () => this.updateStatus());

        // Load script packages
        this.loadScriptPackages();
    }

    createToolbar() {
        // Additional toolbar elements are already in the HTML
        // Add status bar
        const statusBar = document.createElement('div');
        statusBar.className = 'script-editor-status';
        statusBar.innerHTML = `
            <span id="cursor-pos">Line 1, Col 1</span>
            <span id="file-status">No file loaded</span>
            <span id="validation-status">Ready</span>
        `;
        this.window.contentElement.appendChild(statusBar);

        this.statusBar = statusBar;
    }

    updateStatus() {
        const cursor = this.editor.getCursor();
        const line = cursor.line + 1;
        const col = cursor.ch + 1;

        const cursorPos = this.statusBar.querySelector('#cursor-pos');
        if (cursorPos) {
            cursorPos.textContent = `Line ${line}, Col ${col}`;
        }

        const fileStatus = this.statusBar.querySelector('#file-status');
        if (fileStatus) {
            fileStatus.textContent = this.currentFile || 'No file loaded';
        }
    }

    onEditorChange() {
        this.updateStatus();
        this.clearErrorMarkers();

        // Auto-validate after changes (debounced)
        clearTimeout(this.validationTimeout);
        this.validationTimeout = setTimeout(() => this.validateScript(), 1000);
    }

    newFile() {
        const filename = prompt('Enter filename (e.g., script.lua):');
        if (filename) {
            this.currentFile = filename;
            this.editor.setValue('-- New LUA script\n\n');
            this.files.set(filename, '');
            this.updateFileSelector();
            this.updateStatus();
        }
    }

    loadFile(filename) {
        if (!filename) return;

        const content = this.files.get(filename);
        if (content !== undefined) {
            this.currentFile = filename;
            this.editor.setValue(content);
            this.updateStatus();
        }
    }

    saveCurrentFile() {
        if (!this.currentFile) {
            alert('No file selected. Create a new file first.');
            return;
        }

        const content = this.editor.getValue();
        this.files.set(this.currentFile, content);

        // Send to server for persistence
        this.saveToServer(this.currentFile, content);

        this.showOutput(`File "${this.currentFile}" saved successfully.`);
        this.updateFileTree();
    }

    saveToServer(filename, content) {
        // Send via WebSocket to Evennia server
        if (window.Evennia && window.Evennia.msg) {
            window.Evennia.msg('script_save', {
                filename: filename,
                content: content
            });
        }
    }

    runScript() {
        const script = this.editor.getValue();
        if (!script.trim()) {
            this.showOutput('No script to run.');
            return;
        }

        this.showOutput('Running script...');

        // Send script to server for execution
        if (window.Evennia && window.Evennia.msg) {
            window.Evennia.msg('script_execute', {
                script: script,
                debug: this.debugMode,
                breakpoints: Array.from(this.breakpoints)
            });
        }
    }

    toggleDebug() {
        this.debugMode = !this.debugMode;
        const debugBtn = this.window.element.querySelector('#debug-btn');

        if (this.debugMode) {
            debugBtn.textContent = 'Stop Debug';
            debugBtn.classList.add('active');
            this.showOutput('Debug mode enabled. Breakpoints active.');
        } else {
            debugBtn.textContent = 'Debug';
            debugBtn.classList.remove('active');
            this.showOutput('Debug mode disabled.');
        }
    }

    validateScript() {
        const script = this.editor.getValue();
        const errors = this.validateLuaScript(script);

        this.clearErrorMarkers();
        this.validationErrors = errors;

        if (errors.length === 0) {
            this.showOutput('✓ Script validation passed.');
            this.setValidationStatus('Valid', 'success');
        } else {
            this.showValidationErrors(errors);
            this.setValidationStatus(`${errors.length} errors`, 'error');
        }
    }

    validateLuaScript(script) {
        const errors = [];

        // Basic syntax validation (simplified)
        const lines = script.split('\n');

        for (let i = 0; i < lines.length; i++) {
            const line = lines[i];
            const lineNum = i + 1;

            // Check for unmatched brackets
            const openBrackets = (line.match(/\(/g) || []).length;
            const closeBrackets = (line.match(/\)/g) || []).length;
            if (openBrackets !== closeBrackets) {
                errors.push({
                    line: lineNum,
                    message: 'Unmatched parentheses',
                    type: 'syntax'
                });
            }

            // Check for unmatched braces
            const openBraces = (line.match(/\{/g) || []).length;
            const closeBraces = (line.match(/\}/g) || []).length;
            if (openBraces !== closeBraces) {
                errors.push({
                    line: lineNum,
                    message: 'Unmatched braces',
                    type: 'syntax'
                });
            }

            // Check for undefined variables (basic check)
            const words = line.split(/\W+/);
            words.forEach(word => {
                if (word && !this.isValidIdentifier(word) && !this.isApiFunction(word)) {
                    // This is a very basic check - real validation would need a proper LUA parser
                    if (!['and', 'or', 'not', 'true', 'false', 'nil'].includes(word)) {
                        // Skip if it looks like a string or number
                        if (!/^["'].*["']$/.test(word) && !/^\d+$/.test(word)) {
                            errors.push({
                                line: lineNum,
                                message: `Undefined identifier: ${word}`,
                                type: 'warning'
                            });
                        }
                    }
                }
            });
        }

        return errors;
    }

    isValidIdentifier(word) {
        // Check if word is a valid LUA identifier
        return /^[a-zA-Z_][a-zA-Z0-9_]*$/.test(word);
    }

    isApiFunction(word) {
        for (const category in this.apiDefinitions) {
            if (this.apiDefinitions[category][word]) {
                return true;
            }
        }
        return false;
    }

    showValidationErrors(errors) {
        let output = `Found ${errors.length} issues:\n`;

        errors.forEach(error => {
            output += `Line ${error.line}: ${error.message}\n`;

            // Add visual marker in editor
            this.addErrorMarker(error.line - 1, error.message, error.type);
        });

        this.showOutput(output);
    }

    addErrorMarker(line, message, type) {
        const marker = document.createElement('div');
        marker.className = `error-marker ${type}`;
        marker.title = message;
        marker.textContent = type === 'error' ? '✗' : '⚠';

        this.editor.setGutterMarker(line, 'errors', marker);
    }

    clearErrorMarkers() {
        for (let i = 0; i < this.editor.lineCount(); i++) {
            this.editor.setGutterMarker(i, 'errors', null);
        }
    }

    setValidationStatus(text, type) {
        const status = this.statusBar.querySelector('#validation-status');
        if (status) {
            status.textContent = text;
            status.className = `validation-status ${type}`;
        }
    }

    showOutput(text) {
        if (this.outputElement) {
            this.outputElement.textContent = text;
            this.outputElement.scrollTop = this.outputElement.scrollHeight;
        }
    }

    loadApiDefinitions() {
        // Load API definitions from server
        if (window.Evennia && window.Evennia.msg) {
            window.Evennia.msg('get_api_definitions', {});
        }
    }

    loadScriptPackages() {
        // Load available script packages
        if (window.Evennia && window.Evennia.msg) {
            window.Evennia.msg('get_script_packages', {});
        }

        // Populate with sample files for now
        this.files.set('triggers.lua', '-- Sample trigger script\n\n-- Health trigger\ntempTrigger("You have (%d+) hitpoints", [[ health = tonumber(matches[2]) evennia.set_player_stat("health", health) ]])\n');
        this.files.set('aliases.lua', '-- Sample alias script\n\n-- Look alias\npermAlias("l", "look")\n');
        this.files.set('timers.lua', '-- Sample timer script\n\n-- Auto-heal timer\ntempTimer(30, [[ if health < 50 then evennia.send("cast heal") end ]], 0)\n');

        this.updateFileSelector();
        this.updateFileTree();
    }

    updateFileSelector() {
        const selector = this.fileSelector;
        selector.innerHTML = '<option value="">Select file...</option>';

        for (const filename of this.files.keys()) {
            const option = document.createElement('option');
            option.value = filename;
            option.textContent = filename;
            selector.appendChild(option);
        }
    }

    updateFileTree() {
        if (!this.fileTree) return;

        this.fileTree.innerHTML = '<h4>Files</h4>';
        const fileList = document.createElement('ul');
        fileList.className = 'file-tree-list';

        for (const filename of this.files.keys()) {
            const li = document.createElement('li');
            li.textContent = filename;
            li.addEventListener('click', () => this.loadFile(filename));
            fileList.appendChild(li);
        }

        this.fileTree.appendChild(fileList);
    }

    show() {
        if (this.window) {
            this.window.show();
        }
    }

    hide() {
        if (this.window) {
            this.window.hide();
        }
    }

    destroy() {
        if (this.editor) {
            this.editor.toTextArea();
        }
        if (this.window) {
            this.window.destroy();
        }
    }
}

// Global instance
window.MudletScriptEditor = null;

// Initialize when DOM is ready and CodeMirror is available
document.addEventListener('DOMContentLoaded', function() {
    // Load CodeMirror if not already loaded
    if (typeof CodeMirror === 'undefined') {
        const script = document.createElement('script');
        script.src = 'https://cdnjs.cloudflare.com/ajax/libs/codemirror/6.0.1/codemirror.min.js';
        script.onload = function() {
            const link = document.createElement('link');
            link.rel = 'stylesheet';
            link.href = 'https://cdnjs.cloudflare.com/ajax/libs/codemirror/6.0.1/codemirror.min.css';
            document.head.appendChild(link);

            // Load LUA mode
            const luaMode = document.createElement('script');
            luaMode.src = 'https://cdnjs.cloudflare.com/ajax/libs/codemirror/6.0.1/mode/lua/lua.min.js';
            luaMode.onload = () => {
                window.MudletScriptEditor = new MudletScriptEditor();
            };
            document.head.appendChild(luaMode);
        };
        document.head.appendChild(script);
    } else {
        window.MudletScriptEditor = new MudletScriptEditor();
    }
});

// Export for module use
if (typeof module !== 'undefined' && module.exports) {
    module.exports = MudletScriptEditor;
}