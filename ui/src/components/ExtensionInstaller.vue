<template>
  <cv-tile light>
    <h3>{{ $t("extensions.title") }}</h3>
    <p>{{ $t("extensions.help") }}</p>
    <ul v-if="installed.length">
      <li v-for="extension in installed" :key="extension">{{ extension }}</li>
    </ul>
    <cv-form @submit.prevent="install">
      <NsTextInput
        v-model.trim="packageName"
        :label="$t('extensions.package')"
        placeholder="vendor/extension"
        :disabled="busy || disabled"
        required
      />
      <NsTextInput
        v-model.trim="version"
        :label="$t('extensions.version')"
        placeholder="1.2.3"
        :disabled="busy || disabled"
      />
      <NsButton :loading="busy" :disabled="busy || disabled" :icon="Add20">
        {{ $t("extensions.install") }}
      </NsButton>
    </cv-form>
    <NsInlineNotification
      v-if="notice"
      :kind="failed ? 'error' : 'success'"
      :title="notice"
      :showCloseButton="false"
    />
  </cv-tile>
</template>

<script>
import { mapState } from "vuex";
import { IconService, TaskService, UtilService } from "@nethserver/ns8-ui-lib";

export default {
  mixins: [IconService, TaskService, UtilService],
  props: {
    installed: { type: Array, default: () => [] },
    disabled: { type: Boolean, default: false },
  },
  data() {
    return {
      packageName: "",
      version: "",
      busy: false,
      notice: "",
      failed: false,
    };
  },
  computed: mapState(["core", "instanceName"]),
  methods: {
    async install() {
      if (this.busy || this.disabled) return;
      if (
        !/^[a-z0-9]+([_.-][a-z0-9]+)*\/[a-z0-9]+([_.-][a-z0-9]+)*$/.test(
          this.packageName
        ) ||
        (this.version && !/^v?\d+\.\d+\.\d+(\.\d+)?$/.test(this.version))
      ) {
        this.failed = true;
        this.notice = this.$t("extensions.invalid");
        return;
      }
      this.busy = true;
      this.notice = "";
      const action = "install-extension";
      const eventId = this.getUuid();
      const completed = () => {
        this.core.$root.$off(failureEvent, aborted);
        this.busy = false;
        this.failed = false;
        this.notice = this.$t("extensions.installed");
        this.packageName = "";
        this.version = "";
        this.$emit("installed");
      };
      const aborted = () => {
        this.core.$root.$off(successEvent, completed);
        this.core.$root.$off(failureEvent, aborted);
        this.busy = false;
        this.failed = true;
        this.notice = this.$t("extensions.failed");
      };
      const successEvent = `${action}-completed-${eventId}`;
      const failureEvent = `${action}-aborted-${eventId}`;
      this.core.$root.$once(successEvent, completed);
      this.core.$root.$once(failureEvent, aborted);
      try {
        await this.createModuleTaskForApp(this.instanceName, {
          action,
          data: {
            package: this.packageName,
            ...(this.version && { version: this.version }),
          },
          extra: { title: this.$t("extensions.install"), eventId },
        });
      } catch {
        aborted();
      }
    },
  },
};
</script>

<style scoped>
form > *,
p,
ul {
  margin-bottom: 1rem;
}
</style>
