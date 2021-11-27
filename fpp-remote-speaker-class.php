<?php
class fppRemoteSpeaker {
    public $serviceRunning;
    public $pluginDirectory;
    public $config;

    public function __construct() {
        $this->serviceRunning=self::isServiceRunning();
        $this->pluginDirectory="/home/fpp/media/plugins/fpp-remote-speaker";
        if (!file_exists($this->pluginDirectory."/config.json")) {
            file_put_contents($this->pluginDirectory."/config.json",$this->pluginDirectory."/configSample.json"); //move the sample to active config
        }
        $this->config=json_decode(file_get_contents($this->pluginDirectory."/config.json"));
    }

    public function isServiceRunning() {
        if (trim(shell_exec("systemctl is-active fpp-remote-speaker")) == 'active') return true;
        return false;
    }
}
?>