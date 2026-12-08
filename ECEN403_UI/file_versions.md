version changes
    v1.0.1-v1.0.7
        implementation of ui
        
    v1.0.8
        attempting to fix fft

    v1.0.9
        fixing microphone
        attempting to fix fft

    v2.0.1
        added spi communication protocol with pyftdi.spi

    v2.0.2
        added snr calculations
        
    v2.0.3
        fixed fft display
            no longer bugs out after recording too long
            no longer bugs out and requires multiple reconnections

    v2.0.4
        fixed throwing exception error for data listener better
            now gives an error reasoning in log
        updated plot ranges for time and frequency domains
        updated snr calculations
            live updates in plot section
            computing spectral snr using the frequency domain from fft that is already calculated
        fixed plot fft plots not terminating after closing ui

    v2.0.5
        optimization of matplotlib
        reordering of functions
    
    v2.0.6
        repeat of v2.0.6
        optimization of variables
        fixed plotting where mic and receiving sine wave shows when recording

    v2.0.7
        auto connection to com port and ftdi url
    
    v2.0.8
        fixed fft to be convert into db
        fixed snr to match fft conversion