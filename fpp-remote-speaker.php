<?php
ini_set('display_errors',true);
require_once 'fpp-remote-speaker-class.php';

$frs=new fppRemoteSpeaker();

echo <<<EOF
<script>

</script>

<div class="container">
    <div class="row">
        <div class="col">
            <div id="serviceStatus" class="alert alert-danger" role="alert">The Remote Speaker service is not running!</div>
        </div>
    </div>
    <div class="row">
        <div class="col">
            <h1>
                Settings
            </h1>
        </div>
    </div>
    <div class="row">
        <div class="col-2">
            GPIO Mode:
        </div>
        <div class="col-1">
            <select class="form-select" aria-label="GPIO Mode">
                <option value="BOARD">BOARD</option>
                <option value="BCM">BCM</option>
            </select>
        </div>
        <div class="col-9">
            This defines what wiring scheme to use for the GPIO inputs
        </div>
    </div>
    <div class="row">
        <div class="col-2">
            Music Button GPIO:
        </div>
        <div class="col-1">
            <input type="number" class="form-control" id="musicGPIO" value="1">
        </div>
        <div class="col-9">
            What GPIO is being used for the music start button
        </div>
    </div>
    <div class="row">
        <div class="col-2">
            Turn off music after # seconds:
        </div>
        <div class="col-1">
            <input type="number" class="form-control" id="disableAfterSeconds" value="0">
        </div>
        <div class="col-9">
            Will turn off speaker after # seconds.  Set to 0 when using disable after # songs option
        </div>
    </div>
    <div class="row">
        <div class="col-2">
            Turn off music after # songs:
        </div>
        <div class="col-1">
            <input type="number" class="form-control" id="disableAfterSongs" value="1">
        </div>
        <div class="col-9">
            Will turn off speaker after # songs.  Set to 0 when using disable after # seconds option
        </div>
    </div>
    <div class="row">
        <div class="col-2">
            --- Song minimum length:
        </div>
        <div class="col-1">
            <input type="number" class="form-control" id="songMinLength" value="30">
        </div>
        <div class="col-9">
            If the currently playing song has less than # seconds left then also play the next song
        </div>
    </div>

    <div class="row"><p>&nbsp;</p></div>

    <div class="row">
        <table class="table table-hover">
            <tbody>
                <tr style="line-height: 40px;"><td>When the time is between 1700 and 2200 play volume at 80%</td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularEditButton"></td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularDeleteButton"></td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularAddButton"></td></tr>
                <tr style="line-height: 40px;"><td>When the time is between 2200 and 2359 play volume at 60%</td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularEditButton"></td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularDeleteButton"></td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularAddButton"></td></tr>
            </tbody>
        </table>
    </div>

    <div class="row"><p>&nbsp;</p></div>

    <div class="row">
        <table class="table table-hover">
            <tbody>
                <tr style="line-height: 40px;"><td>When the music button is able to be used then play sequence donationButton in a loop in the background</td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularEditButton"></td></tr>
                <tr style="line-height: 40px;"><td>When the donation button is pressed play sequence whatSequence once in the foreground</td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularEditButton"></td></tr>
            </tbody>
        </table>
    </div>

</div>
<br><br><br><hr><br><br>
EOF;

echo "<pre>";
var_dump($frs);

//echo "<pre>"; var_dump($settings);

//$obj=json_decode(file_get_contents('/home/fpp/media/plugins/fpp-remote-speaker/config.json'));
//if ($obj) {
//    echo "<pre>"; var_dump($obj);
//}

//$pluginName="fpp-remote-speaker";
//'pluginDataDirectory'=>$_SERVER['FPPHOME'].'/media/plugindata/'

/*$config=array('disableAfterSeconds'=>-1,
              'disableAfterSongs'=>1,
              'songMinLength'=>30,
              'onVolume'=>70,
              'offVolume'=>0              
);
echo json_encode($config);
*/
?>