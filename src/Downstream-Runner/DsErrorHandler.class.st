"
I replace the error handler of a headless image, which quits at the first unhandled error of any process. An error of a background process is the place where an image with a window would open a debugger. I write it to the journal and end that process, as closing the debugger does, and the run goes on.

An unhandled exception of the main process leaves nothing to continue: I write it as `stopped` and quit.

I answer the messages of `ErrorHandler`, but do not inherit from it: Pharo 13 has them on the class side, and later versions on the instance side.

```smalltalk
(DsErrorHandler journal: (DsJournal on: Transcript)) install
```
"
Class {
	#name : 'DsErrorHandler',
	#superclass : 'Object',
	#instVars : [
		'journal',
		'mainProcess',
		'previous'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsErrorHandler class >> journal: aJournal [

	^ self new
		  journal: aJournal;
		  yourself
]

{ #category : 'private' }
DsErrorHandler >> accessor [

	^ #( #default #defaultErrorHandler ) detect: [ :each | ErrorHandler class includesSelector: each ]
]

{ #category : 'error handling' }
DsErrorHandler >> handleError: anException [

	self handleError: anException log: true
]

{ #category : 'error handling' }
DsErrorHandler >> handleError: anException log: shouldLog [

	Processor activeProcess == mainProcess ifTrue: [
			journal event: 'stopped' with: { ('during' -> journal phase) } exception: anException.
			^ Smalltalk snapshot: false andQuit: true ].
	journal event: 'background' with: { ('during' -> journal phase) } exception: anException.
	Processor activeProcess terminate
]

{ #category : 'error handling' }
DsErrorHandler >> handleNotification: aNotification [

	aNotification resume
]

{ #category : 'error handling' }
DsErrorHandler >> handleWarning: aWarning [

	aWarning resume
]

{ #category : 'initialization' }
DsErrorHandler >> initialize [

	super initialize.
	mainProcess := Processor activeProcess
]

{ #category : 'installation' }
DsErrorHandler >> install [
	"Pharo 13 keeps the handler under another name than later versions."

	previous := ErrorHandler perform: self accessor.
	self use: self
]

{ #category : 'accessing' }
DsErrorHandler >> journal: aJournal [

	journal := aJournal
]

{ #category : 'error handling' }
DsErrorHandler >> logError: anException [

	self handleError: anException
]

{ #category : 'error handling' }
DsErrorHandler >> onPrimitiveError: aString [
	"The VM reports it by itself."

	
]

{ #category : 'installation' }
DsErrorHandler >> uninstall [

	self use: previous
]

{ #category : 'private' }
DsErrorHandler >> use: aHandler [

	ErrorHandler perform: self accessor asMutator with: aHandler
]
