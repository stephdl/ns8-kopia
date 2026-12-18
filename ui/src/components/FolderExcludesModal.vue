<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <NsModal size="large" :visible="!!folder" @modal-hidden="close">
    <template slot="label">{{ $t("machine.modal_label") }}</template>
    <template slot="title"
      ><span class="mono break-word">{{ folder ? folder.path : "" }}</span>
    </template>
    <template slot="content">
      <template v-if="folder">
        <p class="muted mg-bottom-sm">{{ $t("machine.modal_scope") }}</p>
        <fieldset class="mode">
          <legend class="bx--label">{{ $t("machine.mode_legend") }}</legend>
          <cv-radio-group vertical>
            <cv-radio-button
              v-model="mode"
              name="exclude-mode"
              value="path"
              :label="$t('machine.mode_path')"
              :disabled="busy"
            />
            <cv-radio-button
              v-model="mode"
              name="exclude-mode"
              value="pattern"
              :label="$t('machine.mode_pattern')"
              :disabled="busy"
            />
          </cv-radio-group>
        </fieldset>
        <cv-form @submit.prevent="add" class="editor">
          <div class="field">
            <label for="exclude-value" class="bx--label">{{
              mode === "path"
                ? $t("machine.path_label", { folder: folder.path })
                : $t("machine.pattern_label")
            }}</label>
            <div class="field-row">
              <span v-if="mode === 'path'" class="prefix mono" :title="prefix"
                ><bdi>{{ prefix }}</bdi></span
              >
              <!-- Focused on open instead of the Close button, which scrolls a long list to its end -->
              <input
                id="exclude-value"
                ref="value"
                data-modal-primary-focus
                v-model.trim="value"
                type="text"
                class="bx--text-input mono"
                :class="{ 'bx--text-input--invalid': !!invalidMessage }"
                :placeholder="mode === 'path' ? 'Videos' : '*.iso'"
                :disabled="busy"
                :data-invalid="!!invalidMessage"
                autocomplete="off"
              />
              <NsButton
                kind="primary"
                size="field"
                :icon="Add20"
                type="submit"
                :loading="busy && pending === 'add'"
                :disabled="!canAdd"
                >{{ $t("machine.add_exclusion") }}</NsButton
              >
            </div>
            <div v-if="invalidMessage" class="bx--form-requirement field-error">
              {{ invalidMessage }}
            </div>
            <div v-else class="bx--form-helper-text">{{ hint }}</div>
          </div>
        </cv-form>
        <NsInlineNotification
          v-if="error"
          kind="error"
          :title="$t('action.set-client-excludes')"
          :description="error"
          :showCloseButton="false"
        />
        <div v-if="items.length > 1" class="remove-all">
          <template v-if="confirmRemoveAll">
            <span class="remove-all-question">{{
              $t("machine.remove_all_question", { count: items.length })
            }}</span>
            <NsButton
              kind="ghost"
              size="small"
              :disabled="busy"
              @click="confirmRemoveAll = false"
              >{{ core.$t("common.cancel") }}</NsButton
            >
            <NsButton
              kind="danger"
              size="small"
              :loading="busy && pending === 'all'"
              :disabled="busy"
              @click="removeAll"
              >{{ $t("machine.remove_all") }}</NsButton
            >
          </template>
          <NsButton
            v-else
            kind="danger--ghost"
            size="small"
            :icon="TrashCan20"
            :disabled="busy"
            @click="confirmRemoveAll = true"
            >{{ $t("machine.remove_all") }}</NsButton
          >
        </div>
        <!-- The built-in search of NsDataTable never filtered in this window: it filters itself, as in Machines -->
        <cv-search
          v-if="items.length"
          v-model="search"
          :label="$t('machine.search_exclusions')"
          :placeholder="$t('machine.search_exclusions')"
          :clear-aria-label="core.$t('common.clear_search')"
          class="items-search"
        />
        <NsDataTable
          v-if="items.length"
          :allRows="filteredItems"
          :columns="[$t('machine.col_type'), $t('machine.col_exclusion'), '']"
          :rawColumns="['typeLabel', 'text', 'actions']"
          :sortable="true"
          :isLoading="false"
          v-bind="tableLabels"
          class="items"
          @updatePage="itemsPage = $event"
        >
          <template slot="empty-state">
            <NsEmptyState :title="core.$t('common.no_search_results')">
              <template #description>
                <div>
                  {{ core.$t("common.no_search_results_description") }}
                </div>
              </template>
            </NsEmptyState>
          </template>
          <template slot="data">
            <cv-data-table-row
              v-for="item in itemsPage"
              :key="item.type + item.rule"
              :value="item.type + item.rule"
            >
              <cv-data-table-cell class="type-cell">
                <NsTag
                  :kind="tagKinds[item.type]"
                  :label="item.typeLabel"
                  :title="item.type === 'raw' ? $t('machine.raw_hint') : ''"
                />
              </cv-data-table-cell>
              <cv-data-table-cell>
                <span class="mono break-word">{{ item.text }}</span>
                <template v-if="item.paths.length">
                  <cv-link
                    href="#"
                    class="item-files-toggle"
                    :aria-expanded="openRule === item.rule ? 'true' : 'false'"
                    @click.prevent="
                      openRule = openRule === item.rule ? '' : item.rule
                    "
                    >{{
                      $tc("machine.rule_files", item.errorCount, {
                        count: item.errorCount,
                      })
                    }}</cv-link
                  >
                  <ul v-if="openRule === item.rule" class="item-files">
                    <li
                      v-for="group in item.groups"
                      :key="group.dir + '|' + group.rest.join('|')"
                      class="mono break-word"
                    >
                      <template v-if="group.rest.length === 1">{{
                        group.dir + group.rest[0]
                      }}</template>
                      <template v-else>
                        <span class="group-dir">{{ group.dir }}</span>
                        <ul class="group-files">
                          <li v-for="rest in group.rest" :key="rest">
                            {{ rest }}
                          </li>
                        </ul>
                      </template>
                    </li>
                    <li v-if="item.errorCount > item.paths.length">
                      {{
                        $t("machine.rule_files_more", {
                          count: item.errorCount - item.paths.length,
                        })
                      }}
                    </li>
                  </ul>
                </template>
              </cv-data-table-cell>
              <cv-data-table-cell class="remove-cell">
                <NsButton
                  kind="danger--ghost"
                  size="small"
                  :icon="TrashCan20"
                  :disabled="busy"
                  :aria-label="$t('machine.remove_item', { text: item.text })"
                  :title="$t('machine.remove_item', { text: item.text })"
                  @click="remove(item)"
                />
              </cv-data-table-cell>
            </cv-data-table-row>
          </template>
        </NsDataTable>
        <p v-else class="muted">{{ $t("machine.nothing_left_out") }}</p>
        <i18n path="machine.modal_policies" tag="p" class="muted policies">
          <template #policies>
            <cv-link href="#" @click.prevent="goToPolicies">{{
              $t("machine.policies_link")
            }}</cv-link>
          </template>
        </i18n>
      </template>
    </template>
    <template slot="secondary-button">{{ core.$t("common.close") }}</template>
  </NsModal>
</template>

<script>
import { mapState } from "vuex";
import { TaskService, UtilService, IconService } from "@nethserver/ns8-ui-lib";
import ModuleTask from "@/mixins/moduleTask";
import { pathRule } from "@/lib/excludes";

const TAG_KINDS = { path: "blue", pattern: "purple", raw: "gray" };

const WINDOWS_FOLDER = [/^[A-Za-z]:\\/, /^\\\\/];

export default {
  name: "FolderExcludesModal",
  mixins: [TaskService, UtilService, IconService, ModuleTask],
  props: {
    machine: { type: String, default: "" },
    folder: { type: Object, default: null },
    // The list changes only once the page has read the folders again
    refreshing: { type: Boolean, default: false },
  },
  data() {
    return {
      mode: "path",
      value: "",
      loading: false,
      error: "",
      serverError: "",
      confirmRemoveAll: false,
      // The rule whose files are shown
      openRule: "",
      itemsPage: [],
      search: "",
      // Which button keeps its spinner until the list is read again
      pending: "",
    };
  },
  computed: {
    ...mapState(["instanceName", "core"]),
    // The files kept with a name rule count too, so a file name finds its rule
    filteredItems() {
      const search = this.search.trim().toLowerCase();
      if (!search) {
        return this.items;
      }
      return this.items.filter(
        (item) =>
          item.text.toLowerCase().includes(search) ||
          item.typeLabel.toLowerCase().includes(search) ||
          item.paths.some((p) => p.toLowerCase().includes(search))
      );
    },
    tableLabels() {
      return {
        itemsPerPageLabel: this.core.$t("pagination.items_per_page"),
        rangeOfTotalItemsLabel: this.core.$t("pagination.range_of_total_items"),
        ofTotalPagesLabel: this.core.$t("pagination.of_total_pages"),
        backwardText: this.core.$t("pagination.previous_page"),
        forwardText: this.core.$t("pagination.next_page"),
        pageNumberLabel: this.core.$t("pagination.page_number"),
      };
    },
    busy() {
      return this.loading || this.refreshing;
    },
    tagKinds() {
      return TAG_KINDS;
    },
    isWindows() {
      return (
        !!this.folder && WINDOWS_FOLDER.some((p) => p.test(this.folder.path))
      );
    },
    sep() {
      return this.isWindows ? "\\" : "/";
    },
    prefix() {
      return this.folder
        ? this.folder.path.replace(/[\\/]+$/, "") + this.sep
        : "";
    },
    // The folder rule is "/a/b" with forward slashes: show it like the folder writes paths
    items() {
      if (!this.folder) {
        return [];
      }
      return this.folder.excludes.map((e) => {
        const paths = e.paths || [];
        const errorCount = Math.max(e.error_count || 0, paths.length);
        const typeLabel = this.$t("machine.type_" + e.type);
        if (e.type !== "path") {
          return {
            ...e,
            paths,
            groups: this.groupPaths(paths),
            errorCount,
            typeLabel,
            text: e.rule,
          };
        }
        const rule = e.rule.replace(/\\(.)/g, "$1");
        return {
          ...e,
          paths,
          groups: this.groupPaths(paths),
          errorCount,
          typeLabel,
          text: this.fullPath(rule),
        };
      });
    },
    // What the admin typed, without separators around it
    cleaned() {
      return this.mode === "path"
        ? this.value.replace(/^[\\/]+|[\\/]+$/g, "")
        : this.value;
    },
    check() {
      const v = this.cleaned;
      if (!v) {
        return { kind: "empty" };
      }
      if (this.mode === "pattern") {
        if (/[\\/]/.test(v)) {
          return { kind: "error", key: "pattern_has_separator" };
        }
        if (/^[#!]/.test(v)) {
          return { kind: "error", key: "pattern_starts_special" };
        }
      } else {
        const parts = v.split(/[\\/]+/);
        if (parts.includes("..")) {
          return { kind: "error", key: "path_goes_up" };
        }
        if (parts.includes(".")) {
          return { kind: "error", key: "path_dot" };
        }
      }
      const rule = this.mode === "path" ? pathRule(v) : v;
      if (
        this.folder.excludes.some(
          (e) => e.type === this.mode && e.rule === rule
        )
      ) {
        return { kind: "error", key: "exclude_exists" };
      }
      return { kind: "ok" };
    },
    invalidMessage() {
      if (this.serverError) {
        return this.serverError;
      }
      return this.check.kind === "error"
        ? this.$t("machine." + this.check.key)
        : "";
    },
    hint() {
      const v = this.cleaned;
      if (this.mode === "path") {
        return v
          ? this.$t("machine.hint_path", { path: this.prefix + v })
          : this.$t("machine.hint_path_empty");
      }
      if (!v) {
        return this.$t("machine.hint_pattern_empty");
      }
      const key = /[*?[]/.test(v)
        ? "machine.hint_pattern_wildcard"
        : "machine.hint_pattern";
      return this.$t(key, { pattern: v, folder: this.folder.path });
    },
    canAdd() {
      return !this.busy && this.check.kind === "ok";
    },
  },
  watch: {
    folder(now, before) {
      if (!now || !before || now.path !== before.path) {
        this.value = "";
        this.error = "";
        this.mode = "path";
        this.confirmRemoveAll = false;
        this.search = "";
      }
    },
    value() {
      this.serverError = "";
    },
    refreshing(now) {
      if (!now) {
        this.confirmRemoveAll = false;
        this.pending = "";
      }
    },
    mode() {
      this.value = "";
      this.serverError = "";
    },
  },
  methods: {
    close() {
      this.$emit("close");
    },
    goToPolicies() {
      this.close();
      this.goToAppPage(this.instanceName, "policies", {
        section: "exclusions",
      });
    },
    // The server gets the whole list of the folder and answers for it
    save(excludes, onDone, onInvalid) {
      this.loading = true;
      this.error = "";
      const fail = (message) => {
        this.error = message;
        this.loading = false;
        this.pending = "";
      };
      this.runModuleTask({
        action: "set-client-excludes",
        data: { name: this.machine, path: this.folder.path, excludes },
        completed: () => {
          this.loading = false;
          onDone();
          this.$emit("changed");
        },
        validationFailed: (errors) => {
          this.loading = false;
          this.pending = "";
          const key = "machine." + errors[0].error;
          const message = this.$te(key)
            ? this.$t(key)
            : this.$t("error.generic_error");
          onInvalid(message);
        },
        aborted: fail,
        failed: fail,
      });
    },
    // Stored rules go back verbatim: the server keeps their type
    current() {
      return this.folder.excludes.map((e) => ({ type: "raw", value: e.rule }));
    },
    add() {
      if (!this.canAdd) {
        return;
      }
      const excludes = this.current().concat({
        type: this.mode,
        value: this.cleaned,
      });
      this.pending = "add";
      this.save(
        excludes,
        () => {
          this.value = "";
        },
        (message) => {
          this.serverError = message;
        }
      );
    },
    // A path below the folder, written as the machine writes it
    fullPath(path) {
      const rel = path.replace(/^[\\/]+/, "");
      return this.prefix + (this.isWindows ? rel.replace(/\//g, "\\") : rel);
    },
    // One group per top folder, written once with the parts all its paths share
    groupPaths(paths) {
      const byTop = new Map();
      for (const path of paths) {
        const parts = path.split(/[\\/]+/).filter(Boolean);
        const top = parts.length > 1 ? parts[0] : "";
        if (!byTop.has(top)) {
          byTop.set(top, []);
        }
        byTop.get(top).push(parts);
      }
      return [...byTop.values()].map((list) => {
        // Keep the file name out of the shared part, so a single path still shows it
        let shared = list[0].length - 1;
        for (const parts of list.slice(1)) {
          shared = Math.min(shared, parts.length - 1);
          for (let i = 0; i < shared; i++) {
            if (parts[i] !== list[0][i]) {
              shared = i;
              break;
            }
          }
        }
        const dir = this.fullPath(list[0].slice(0, shared).join("/"));
        return {
          dir: shared && !dir.endsWith(this.sep) ? dir + this.sep : dir,
          rest: list.map((parts) => parts.slice(shared).join(this.sep)),
        };
      });
    },
    removeAll() {
      this.pending = "all";
      this.save(
        [],
        () => {},
        (message) => {
          this.error = message;
        }
      );
    },
    remove(item) {
      const excludes = this.current().filter((e) => e.value !== item.rule);
      this.save(
        excludes,
        () => {},
        (message) => {
          this.error = message;
        }
      );
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.mono {
  font-family: monospace;
}

.muted {
  color: $text-02;
}

.mg-bottom-sm {
  margin-bottom: $spacing-05;
}

.break-word {
  overflow-wrap: anywhere;
}

.mode {
  border: 0;
  margin: 0 0 $spacing-05;
  padding: 0;
}

.field-row {
  display: flex;
  flex-wrap: wrap;
  align-items: stretch;
  gap: $spacing-03;
}

.field-row .bx--text-input {
  flex: 1 1 10rem;
  min-width: 0;
}

// A long folder ends with an ellipsis on the left, so the part next to the input stays readable
.prefix {
  display: flex;
  align-items: center;
  max-width: 60%;
  padding: 0 $spacing-03;
  white-space: nowrap;
  overflow: hidden;
  direction: rtl;
  text-overflow: ellipsis;
  background-color: $ui-03;
  border-bottom: 1px solid $ui-04;
  font-size: 0.875rem;
}

.field-error {
  color: $support-01;
}

.items {
  margin: $spacing-05 0;
}

.items-search {
  margin-top: $spacing-05;
}

.remove-all {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: $spacing-03;
  margin-top: $spacing-05;
}

.remove-all-question {
  color: $text-02;
}

.type-cell {
  width: 1%;
  white-space: nowrap;
}

.remove-cell {
  width: 1%;
  text-align: right;
}

.item-files-toggle {
  display: block;
  margin-top: $spacing-01;
}

// A long list scrolls inside the rule, so the other rules stay in sight
.item-files {
  margin-top: $spacing-02;
  max-height: 12rem;
  overflow-y: auto;
  color: $text-02;
  font-size: 0.75rem;
  user-select: text;
}

.group-dir {
  font-weight: 600;
}

.group-files {
  padding-left: $spacing-05;
}

.policies {
  margin-top: $spacing-05;
  font-size: 0.875rem;
}
</style>
