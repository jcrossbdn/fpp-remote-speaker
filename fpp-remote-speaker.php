<?php
ini_set('display_errors',true);
require_once 'fpp-remote-speaker-class.php';

$frs=new fppRemoteSpeaker();

echo <<<EOF
<script>
    let frsurl="http://192.168.10.104:8080";

    function musicOn() {
        $.get(frsurl + "/music/on")
    }

    function musicOff() {
        $.get(frsurl + "/music/off")
    }

    function getStatus(loadConfig) {
        loadConfig=loadConfig || false;
        $.get(frsurl + "/getDetails")
        .done(function (data) {
            console.log(data);
            if (data.hasOwnProperty('currentSong')) {
                $("#serviceStatus").addClass("alert-success").removeClass("alert-danger").html("<font style='color:black'>The Remote Speaker service is running!</font>");

                if (loadConfig==true) {
                    console.log("Load config here");
                }

                let html="";
                if (data.fppPlaying=='False') html += "FPP is not currently playing any sequence<br>";
                else  {
                    html += "FPP is currently playing " + data.currentSong + " and has " + data.remaining + " remaining<br>";
                    if (data.localPlaying=='False') html += "Speaker is currently off";
                    else {
                        html += "Speaker is currently ON at " + data.volume + "%<br>";
                        html += "There are " + (data.loadedConfig.disableAfterSongs - data.localPlayedSongs) + " songs remaining before turning off<br>";
                    }
                }
                if (data.forcedOn==true) html += "<br>Speaker has been forced on<br>";
                html += "<br><br><hr><br><br>";
                $("#speakerStatus").html(html);
            }
            else {
                $("#serviceStatus").addClass("alert-danger").removeClass("alert-success").html("The Remote Speaker service is not running!");
            }
        })
        .fail(function() {
            $("#serviceStatus").addClass("alert-danger").removeClass("alert-success").html("The Remote Speaker service is not running!");
        });
        setTimeout(getStatus, 1000);
    }

    $(document).ready(function() {
        getStatus(true);

        $("#musicOn").on('click', function() {
            musicOn();
        });
        $("#musicOff").on('click', function() {
            musicOff();
        });
        $("#forceOn").on('click', function() {
            $.get(frsurl + "/music/forceOn")
        });
        $("#forceOff").on('click', function() {
            $.get(frsurl + "/music/forceOff")
        });
    });
</script>



<div class="container">
    <div class="row">
        <div class="col-12">
            <!--<div id="serviceStatus" class="alert alert-danger" role="alert">The Remote Speaker service is not running!</div>-->
            <div id="serviceStatus" class="alert alert-success" role="alert">The Remote Speaker service is running!</div>
        </div>
    </div>
    <div class="row">
        <div class="col-12">
            <div id="speakerStatus"</div>
        </div>
    </div>

    <div class="row">
        <div class="col-12">
            <div id='musicOn' style='cursor:pointer'>Turn Speaker on</div>
            <div id='musicOff' style='cursor:pointer'>Turn Speaker off</div><br>
            <div id='forceOn' style='cursor:pointer'>Force on</div>
            <div id='forceOff' style='cursor:pointer'>Force off</div><br>

            <div><a href='http://192.168.10.104:8080/getDetails' target='_blank'>Get Details</a></div><br>
        </div>
        <div class="col-12">
            <br><br>
        </div>
    </div>

    <div class="row">
        <div class="col-12">
            <h1>
                Turn off after
            </h1>
        </div>
    </div>
    <div class="row form-group">
        <div class="col-6">
            <div class="btn-group btn-group-toggle" data-toggle="buttons">
                <label class="btn btn-success active">
                <input type="radio" name="turnOff" id="turnOffSongs" autocomplete="off" checked> Songs
                </label>
                <label class="btn btn-secondary">
                <input type="radio" name="turnOff" id="turnOffSeconds" autocomplete="off"> Seconds
                </label>
            </div>
        </div>
    </div>
    <div id="turnOffSongsSettings">
        <div class="row form-group">        
            <div class="col col-3">
                <input type="number" class="form-control" id="disableAfterSongs" value="1">
            </div>
            <div class="col col-9">
                Turn off speaker after # songs.
            </div>
        </div>
        <div class="row form-group">
            <div class="col col-3">
                <input type="number" class="form-control" id="disableAfterSongsMinLength" value="30">
            </div>
            <div class="col col-9">
                Current Song Minimum Length Seconds (less will play # songs plus one)
            </div>
        </div>
    </div>
    <!--<div id="turnOffSecondsSettings">
        <div class="row form-group">        
            <div class="col col-3">
                <input type="number" class="form-control" id="disableAfterSeconds" value="0">
            </div>
            <div class="col col-9">
                Turn off speaker after # seconds.
            </div>
        </div>
    </div>
    -->

    <div class="row">
        <div class="col-12">
            <h1>
                Volumes <button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularAddButton">
            </h1>
        </div>
    </div>
    <div class="row form-group">
        <div class="col-12">
            <table border=1 frame=void rules=rows class="table table-hover">
                <tbody>
                    <tr style="line-height: 40px;"><td>Between 1700 and 2200 play at 95%</td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularEditButton"></td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularDeleteButton"></td></tr>
                    <tr style="line-height: 40px;"><td>Between 2200 and 2359 play at 60%</td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularEditButton"></td><td><button style="margin-left: 20px;" class="circularButton circularButton-sm circularButton-visible circularDeleteButton"></td></tr>
                </tbody>
            </table>
        </div>
    </div>

    <div class="row">
        <div class="col-12">
            <h1>
                Music Button
            </h1>
        </div>
    </div>
    <div class="row form-group">
        <div class="col col-3">
            <input type="number" class="form-control" id="musicButtonGPIO" value="37">
        </div>
        <div class="col col-9">
            Music button is connected to GPIO
        </div>
    </div>
    <div class="row form-group">
        <div class="col col-3">    
            <select class="form-select">
                <option value="1">musicButton</option>
            </select>
        </div>
        <div class="col-12 col-sm-12 col-lg-9">
            When speaker is inactive play this effect in a loop in the background
        </div>
    </div>

    <div class="row">
        <div class="col-12">
            <h1>
                GPIO Settings
            </h1>
        </div>
    </div>
    <div class="row form-group">
        <div class="col col-3">
            <select class="form-select" aria-label="GPIO Mode">
                <option value="BOARD">BOARD</option>
                <option value="BCM">BCM</option>
            </select>
        </div>
        <div class="col col-9">
            GPIO Mode
        </div>
    </div>
</div>

<!--<br><br><hr><br><br>

<div class="container">
    <div class="row">
        <div class="col-12">
            <div id="serviceStatus" class="alert alert-danger" role="alert">The Remote Speaker service is not running!</div>
        </div>
    </div>
    <div class="row">
        <div class="col-12">
            <h1>
                Settings
            </h1>
        </div>
    </div>
    <div class="row form-group">
        <div class="col col-6 col-xl-2">
            GPIO Mode:
        </div>
        <div class="float-start col col-2 col-xl-1">
            <select class="form-select" aria-label="GPIO Mode">
                <option value="BOARD">BOARD</option>
                <option value="BCM">BCM</option>
            </select>
        </div>
        <div class="col col-12 col-xl-9">
            This defines what wiring scheme to use for the GPIO inputs
        </div>
    </div>
    <div class="row form-group">
        <div class="col col-6 col-xl-2">
            Music Button GPIO:
        </div>
        <div class="float-start col col-2 col-xs-6 col-xl-1">
            <input type="number" class="form-control" id="musicGPIO" value="1">
        </div>
        <div class="col col-12 col-xl-9">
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
-->
EOF;

echo "<table border=1><tr><td>Button</td><td>Time</td></tr>";
$pressLog=file_get_contents('/home/fpp/media/plugins/fpp-remote-speaker/buttonPress.log');
$pressLogRows=explode("\n",$pressLog);
foreach ($pressLogRows as $rowData) {
    if (trim($rowData)=='') continue;
    $obj=json_decode($rowData);
    echo "<tr><td>";
    if ($obj->b=='M') echo "Music";
    elseif ($obj->b=='D') echo "Donation";
    else echo "Unknown";
    echo "</td><td>".date("Y-m-d H:i:s",$obj->t)."</td></tr>";
}
echo "</table>";
echo "<a href='https://codepen.io/team/css-tricks/pen/289ddf6daa8575b3c44914921f4a741f' target='_blank'>codepen css graphs</a>";

echo "<br><br><br><br><pre>";
var_dump($frs);
echo "<hr><hr>";
//var_dump($settings);
echo "/api/files/effects returns \$files[]['name']=musicButton.eseq";
/*
$('.playlistEntriesBody').on('click','.playlistRowEditButton',function() {
  EditPlaylistEntry();
  $('#playlistEntryProperties').fppDialog({
      title:'Edit Entry',
      buttons: {
          "Save":{
              click: function() {
                  AddPlaylistEntry(1);
                  ($'#playlistEntryProperties').fppDialog('close');
              },
              class:'btn=success'
          }
      }
  })  
});
*/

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
