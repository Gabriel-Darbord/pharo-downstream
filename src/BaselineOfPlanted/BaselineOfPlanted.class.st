"
I load the planted projects, which test the tool as a whole. Each one is a group with the name of its package. The groups `Library` and `Change` make the two images.

```smalltalk
Metacello new
	baseline: 'Planted';
	repository: 'tonel:///path/to/the/copy';
	load: #( 'Library' 'Change' )
```
"
Class {
	#name : 'BaselineOfPlanted',
	#superclass : 'BaselineOf',
	#category : 'BaselineOfPlanted',
	#package : 'BaselineOfPlanted'
}

{ #category : 'baselines' }
BaselineOfPlanted >> baseline: spec [

	<baseline>
	spec for: #common do: [
			spec
				package: 'Planted-Library';
				package: 'Planted-Change' with: [ spec requires: #( 'Planted-Library' ) ].
			self projectPackages do: [ :each | spec package: each ].
			spec
				group: 'Library' with: #( 'Planted-Library' );
				group: 'Change' with: #( 'Planted-Change' );
				group: 'default' with: #( 'Library' ) ]
]

{ #category : 'accessing' }
BaselineOfPlanted >> projectPackages [
	"They do not require the library: it stands for Pharo, so the image has it already, changed or not.
	No group has `Planted-Uses-CI` and `Planted-SilentUses-Pharo9`, as many repositories have packages that no baseline loads."

	^ #( 'Planted-RemovedMethod' 'Planted-RenamedClass' 'Planted-ChangedAnswer' 'Planted-Override' 'Planted-HiddenChange'
	     'Planted-OldFailure' 'Planted-RandomFailure' 'Planted-LoadError' 'Planted-EndlessLoop' 'Planted-FrozenImage'
	     'Planted-Crash' 'Planted-BackgroundError' 'Planted-ResourceSetUp' 'Planted-AbsentResource'
	     'Planted-Uses' 'Planted-SilentUses' )
]
