"
I write what happens in the image, one JSON object per line, and flush each line at once. The program that started the image reads them, so what happened before a crash or a hang is not lost.

`phase` says what the image does now: `load`, `after the load`, the name of the test that runs, or `after the tests`. An error of a background process is written with the phase it came in.

```smalltalk
String streamContents: [ :s |
	(DsJournal on: s) event: 'loaded' with: { 'seconds' -> 12 } ]
```
"
Class {
	#name : 'DsJournal',
	#superclass : 'Object',
	#instVars : [
		'stream',
		'phase',
		'mutex'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsJournal class >> on: aStream [

	^ self new
		  stream: aStream;
		  yourself
]

{ #category : 'private' }
DsJournal >> causeOf: anException [
	"SUnit says of an error in a process that a test started only that there was one. The error itself is behind it."

	| seen cause |
	seen := IdentitySet new.
	cause := anException.
	[ seen includes: cause ] whileFalse: [
			seen add: cause.
			cause := self nextCauseOf: cause ].
	^ cause
]

{ #category : 'private' }
DsJournal >> describe: anException [
	"Answer what an exception says as associations. The text of an exception runs code of the project, which can fail too."

	| cause |
	cause := self causeOf: anException.
	^ {
		  ('class' -> cause class name asString).
		  ('text' -> (self textOf: cause)).
		  ('details' -> (self detailsOf: cause)).
		  ('stack' -> (DsStack on: cause signalerContext) frames) }
]

{ #category : 'private' }
DsJournal >> detailsOf: anException [
	"What a message that was not understood says as data, so that nobody has to read it from a text."

	| details |
	details := OrderedDictionary new.
	(anException isKindOf: MessageNotUnderstood) ifTrue: [
			details
				at: 'selector' put: anException message selector asString;
				at: 'receiver' put: (DsStack classNameOf: anException receiver) ].
	^ details
]

{ #category : 'writing' }
DsJournal >> event: aString [

	self event: aString with: #(  )
]

{ #category : 'writing' }
DsJournal >> event: aString with: associations [
	"Background processes write too: one line at a time."

	| line |
	line := OrderedDictionary new.
	line at: 'event' put: aString.
	associations do: [ :each | line at: each key put: each value ].
	mutex critical: [
			stream
				nextPutAll: (STONJSON toString: line);
				lf;
				flush ]
]

{ #category : 'writing' }
DsJournal >> event: aString with: associations exception: anException [

	self event: aString with: associations asArray , (self describe: anException)
]

{ #category : 'initialization' }
DsJournal >> initialize [

	super initialize.
	phase := 'start'.
	mutex := Mutex new
]

{ #category : 'private' }
DsJournal >> nextCauseOf: anException [

	(anException isKindOf: UnhandledException) ifTrue: [ ^ anException exception ].
	(anException isKindOf: TestFailedByForkedProcess) ifFalse: [ ^ anException ].
	^ anException executionEnvironment backgroundFailures ifEmpty: [ anException ] ifNotEmpty: [ :failures | failures anyOne ]
]

{ #category : 'accessing' }
DsJournal >> phase [

	^ phase
]

{ #category : 'accessing' }
DsJournal >> phase: aString [

	phase := aString
]

{ #category : 'accessing' }
DsJournal >> stream: aStream [

	stream := aStream
]

{ #category : 'private' }
DsJournal >> textOf: anException [

	^ [ (anException messageText ifNil: [ anException description ]) asString truncateTo: 2000 ]
		  on: Error
		  do: [ :e | 'the text of the error fails with ' , e class name ]
]
