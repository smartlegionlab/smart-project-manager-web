(function () {
    'use strict';

    function getCookie(name) {
        var match = document.cookie.match(new RegExp('(^|;\\s*)' + name + '=([^;]*)'));
        if (match) {
            return decodeURIComponent(match[2]);
        }
        var input = document.querySelector('#appCsrf input[name="csrfmiddlewaretoken"]');
        return input ? input.value : null;
    }

    function notify(message, status) {
        UIkit.notification({ message: message, status: status || 'success', pos: 'bottom-right', timeout: 4000 });
    }

    window.appNotify = notify;
    window.appGetCookie = getCookie;

    function setupConfirmations() {
        document.querySelectorAll('form.js-confirm').forEach(function (form) {
            form.addEventListener('submit', function (event) {
                if (form.dataset.confirmed === '1') {
                    return;
                }
                event.preventDefault();
                var message = form.getAttribute('data-message') || 'Are you sure?';
                var modal = document.getElementById('appConfirmModal');
                if (!modal) {
                    if (window.confirm(message)) {
                        form.dataset.confirmed = '1';
                        form.submit();
                    }
                    return;
                }
                modal.querySelector('[data-confirm-text]').textContent = message;
                var confirmButton = modal.querySelector('[data-confirm-accept]');
                var handler = function () {
                    form.dataset.confirmed = '1';
                    UIkit.modal(modal).hide();
                    form.submit();
                };
                confirmButton.onclick = handler;
                UIkit.modal(modal).show();
            });
        });
    }

    function setupPalette() {
        var modalEl = document.getElementById('appPalette');
        var input = document.getElementById('appPaletteInput');
        var results = document.getElementById('appPaletteResults');
        if (!modalEl || !input || !results) {
            return;
        }
        var modal = UIkit.modal(modalEl);
        var timer = null;
        var requestId = 0;

        function open() {
            modal.show();
            setTimeout(function () { input.focus(); }, 60);
        }

        document.querySelectorAll('.app-palette-trigger').forEach(function (trigger) {
            trigger.addEventListener('click', function (event) {
                event.preventDefault();
                open();
            });
        });

        document.addEventListener('keydown', function (event) {
            if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
                event.preventDefault();
                open();
            }
            if (event.altKey && (event.ctrlKey || event.metaKey)) {
                var target = null;
                if (event.key.toLowerCase() === 'n') {
                    target = '/projects/?new=project';
                } else if (event.key.toLowerCase() === 'i') {
                    target = '/projects/ideas/';
                } else if (event.key.toLowerCase() === 'h') {
                    target = '/projects/';
                }
                if (target) {
                    event.preventDefault();
                    window.location.assign(target);
                }
            }
            if (event.key === 'Escape' && modal.isActive()) {
                modal.hide();
            }
        });

        function render(data) {
            results.innerHTML = '';
            if (!data.groups || !data.groups.length) {
                results.innerHTML = '<div class="app-palette-hint">No matches found.</div>';
                return;
            }
            data.groups.forEach(function (group) {
                var label = document.createElement('div');
                label.className = 'app-palette-group-label';
                label.textContent = group.label;
                results.appendChild(label);
                group.items.forEach(function (item) {
                    var link = document.createElement('a');
                    link.className = 'app-palette-item';
                    link.href = item.url;
                    var title = document.createElement('div');
                    title.className = 'app-palette-item-title';
                    title.textContent = item.title;
                    var subtitle = document.createElement('div');
                    subtitle.className = 'app-palette-item-sub';
                    subtitle.textContent = item.subtitle || '';
                    link.appendChild(title);
                    if (item.subtitle) {
                        link.appendChild(subtitle);
                    }
                    results.appendChild(link);
                });
            });
        }

        input.addEventListener('input', function () {
            clearTimeout(timer);
            var query = input.value.trim();
            if (query.length < 2) {
                results.innerHTML = '<div class="app-palette-hint">Type at least two characters to search.</div>';
                return;
            }
            timer = setTimeout(function () {
                var current = ++requestId;
                fetch('/projects/search/?q=' + encodeURIComponent(query), {
                    headers: { 'Accept': 'application/json' }
                })
                    .then(function (response) {
                        if (!response.ok) {
                            throw new Error('Search failed');
                        }
                        return response.json();
                    })
                    .then(function (data) {
                        if (current === requestId) {
                            render(data);
                        }
                    })
                    .catch(function () {
                        results.innerHTML = '<div class="app-palette-hint">Search is unavailable.</div>';
                    });
            }, 180);
        });
    }

    function setupDropdownPositioning() {
        function clamp(details) {
            var list = details.querySelector('.app-row-menu-list');
            if (!list) {
                return;
            }
            list.style.left = '';
            list.style.right = '';
            if (window.innerWidth > 639) {
                return;
            }
            var rect = list.getBoundingClientRect();
            if (rect.left < 12) {
                list.style.left = '0';
                list.style.right = 'auto';
            } else if (rect.right > window.innerWidth - 12) {
                list.style.left = 'auto';
                list.style.right = '0';
            }
        }

        document.addEventListener('toggle', function (event) {
            if (event.target.matches && event.target.matches('details.app-dropdown') && event.target.open) {
                clamp(event.target);
            }
        }, true);

        window.addEventListener('resize', function () {
            document.querySelectorAll('details.app-dropdown[open]').forEach(clamp);
        });
    }

    document.addEventListener('DOMContentLoaded', function () {
        setupConfirmations();
        setupPalette();
        setupDropdownPositioning();
    });
}());
